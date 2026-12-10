# lambda/index.py
import json
import os
import boto3
import re  # 正規表現モジュールをインポート
from datetime import datetime, timedelta, timezone
from botocore.config import Config
from botocore.exceptions import ClientError
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


# Lambda コンテキストからリージョンを抽出する関数
def extract_region_from_arn(arn):
    # ARN 形式: arn:aws:lambda:region:account-id:function:function-name
    match = re.search('arn:aws:lambda:([^:]+):', arn)
    if match:
        return match.group(1)
    return "us-east-1"  # デフォルト値

# Bedrock 設定（旧実装。現在のリクエスト経路では使用しない）
bedrock_client = None
bedrock_region = None

# Gemini API 設定
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_API_KEY_SECRET_ARN = os.environ.get("GEMINI_API_KEY_SECRET_ARN", "")
gemini_api_key = None

# 旧 Bedrock 経路は移行時の参照用に保持。lambda_handler からは呼び出さない。
SHARED_BEDROCK_ROLE_ARN = os.environ.get("SHARED_BEDROCK_ROLE_ARN", "")
use_shared_bedrock = False   # 一度切り替えたら、この Lambda が動いている間は共有のほうを使う
shared_bedrock_client = None
shared_bedrock_expiration = None


def cannot_use_own_bedrock(error):
    # 自分のアカウントの Bedrock が使えないことを表すエラーかどうか
    if not isinstance(error, ClientError):
        return False
    code = error.response.get("Error", {}).get("Code", "")
    message = error.response.get("Error", {}).get("Message", "")
    return ((code == "AccessDeniedException" and "being verified" in message)
            or (code == "ThrottlingException" and "tokens per day" in message))


def get_shared_bedrock_client():
    # 共有のロールを引き受け、その一時的な認証情報で Bedrock のクライアントを作る。
    # 認証情報は 1 時間で切れるので、残りが 5 分を切ったら作り直す
    global shared_bedrock_client, shared_bedrock_expiration
    now = datetime.now(timezone.utc)
    if shared_bedrock_client is None or shared_bedrock_expiration - now < timedelta(minutes=5):
        sts = boto3.client('sts', region_name=bedrock_region)
        credentials = sts.assume_role(
            RoleArn=SHARED_BEDROCK_ROLE_ARN,
            RoleSessionName="simplechat-shared-bedrock"
        )["Credentials"]
        shared_bedrock_client = boto3.client(
            'bedrock-runtime',
            region_name=bedrock_region,
            aws_access_key_id=credentials["AccessKeyId"],
            aws_secret_access_key=credentials["SecretAccessKey"],
            aws_session_token=credentials["SessionToken"]
        )
        shared_bedrock_expiration = credentials["Expiration"]
    return shared_bedrock_client


def invoke_bedrock(**kwargs):
    # まず自分のアカウントの Bedrock を呼び、使えないときだけ共有のほうに切り替える
    global use_shared_bedrock
    if not use_shared_bedrock:
        try:
            return bedrock_client.invoke_model(**kwargs)
        except ClientError as error:
            if not SHARED_BEDROCK_ROLE_ARN or not cannot_use_own_bedrock(error):
                raise
            print("This account cannot use Bedrock yet:", error.response["Error"]["Code"])
            print("Switching to the shared Bedrock role (temporary, for lecture 7):", SHARED_BEDROCK_ROLE_ARN)
            use_shared_bedrock = True
    return get_shared_bedrock_client().invoke_model(**kwargs)


def get_gemini_api_key():
    global gemini_api_key
    if gemini_api_key is None:
        if not GEMINI_API_KEY_SECRET_ARN:
            raise RuntimeError("GEMINI_API_KEY_SECRET_ARN is not configured")
        secret = boto3.client(
            "secretsmanager",
            config=Config(connect_timeout=3, read_timeout=5)
        ).get_secret_value(
            SecretId=GEMINI_API_KEY_SECRET_ARN
        ).get("SecretString")
        if not isinstance(secret, str) or not secret.strip():
            raise RuntimeError("Gemini API key secret is empty or not a string")
        try:
            json.loads(secret)
            secret_format = "JSON"
        except (json.JSONDecodeError, RecursionError):
            secret_format = "plain text"
        print("Gemini API key secret format:", secret_format)
        secret_data = json.loads(secret)
        gemini_api_key = secret_data["Gemini API Key"].strip()
    return gemini_api_key


def safe_gemini_error_message(message):
    if not isinstance(message, str):
        return "Detailed error message omitted."

    message = message.strip()
    if message in (
        "API key not valid. Please pass a valid API key.",
        "Invalid API key. Please pass a valid API key.",
    ):
        return "Gemini rejected the API key."
    if re.fullmatch(
        r"models/[A-Za-z0-9._-]+ is not found for API version v1beta, "
        r"or is not supported for generateContent\. Call ListModels to see "
        r"the list of available models and their supported methods\.",
        message,
    ):
        return "The requested model is unavailable or does not support generateContent."
    return "Detailed error message omitted because it could not be safely sanitized."


def invoke_gemini(messages):
    contents = [
        {
            "role": "model" if msg["role"] == "assistant" else "user",
            "parts": [{"text": msg["content"]}]
        }
        for msg in messages
    ]
    request_payload = {
        "contents": contents,
        "generationConfig": {
            "maxOutputTokens": 512,
            "temperature": 0.7,
            "topP": 0.9
        }
    }
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{quote(GEMINI_MODEL, safe='')}:generateContent"
    )
    request = Request(
        endpoint,
        data=json.dumps(request_payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": get_gemini_api_key()
        },
        method="POST"
    )

    try:
        with urlopen(request, timeout=20) as response:
            response_body = json.loads(response.read())
    except HTTPError as error:
        try:
            error_body = json.loads(error.read())
        except (json.JSONDecodeError, UnicodeDecodeError, OSError, ValueError):
            error_body = {}
        if not isinstance(error_body, dict):
            error_body = {}
        gemini_error = error_body.get("error")
        if not isinstance(gemini_error, dict):
            gemini_error = {}
        gemini_status = gemini_error.get("status")
        if not isinstance(gemini_status, str) or not re.fullmatch(
            r"[A-Z][A-Z0-9_]{0,63}", gemini_status
        ):
            gemini_status = "unknown"
        safe_message = safe_gemini_error_message(gemini_error.get("message"))
        print(
            f"Gemini API error: HTTP {error.code}, "
            f"status={gemini_status}, message={safe_message}"
        )
        raise RuntimeError(f"Gemini API returned HTTP {error.code}") from error
    except URLError as error:
        raise RuntimeError("Could not connect to Gemini API") from error

    candidates = response_body.get("candidates", [])
    if not candidates:
        block_reason = response_body.get("promptFeedback", {}).get("blockReason")
        raise RuntimeError(f"Gemini returned no candidates (block reason: {block_reason})")

    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(
        part["text"] for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    )
    if not text:
        raise RuntimeError("Gemini returned no response text")
    return text


# 1 回のリクエストで受け付ける量の上限（API 利用料が増えすぎないようにする）
MAX_MESSAGE_CHARS = 4000     # 1 つのメッセージの文字数
MAX_HISTORY_MESSAGES = 20    # モデルに送る会話の履歴の数（古いものから捨てる）

# 画面に返す HTTP ヘッダー（CORS）
RESPONSE_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token",
    "Access-Control-Allow-Methods": "OPTIONS,POST"
}


# リクエストの内容に誤りがあるときに使う例外（400 を返す）
class BadRequest(Exception):
    pass


def make_response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": RESPONSE_HEADERS,
        "body": json.dumps(body)
    }


# リクエストボディを確かめ、メッセージと会話履歴を取り出す
def parse_request(event):
    try:
        body = json.loads(event.get('body') or '')
    except json.JSONDecodeError:
        raise BadRequest("request body must be JSON")
    if not isinstance(body, dict):
        raise BadRequest("request body must be a JSON object")

    message = body.get('message')
    if not isinstance(message, str) or not message.strip():
        raise BadRequest("message must be a non-empty string")
    if len(message) > MAX_MESSAGE_CHARS:
        raise BadRequest(f"message must be at most {MAX_MESSAGE_CHARS} characters")

    conversation_history = body.get('conversationHistory', [])
    if not isinstance(conversation_history, list):
        raise BadRequest("conversationHistory must be a list")
    for msg in conversation_history:
        if (not isinstance(msg, dict)
                or msg.get("role") not in ("user", "assistant")
                or not isinstance(msg.get("content"), str)
                or len(msg["content"]) > MAX_MESSAGE_CHARS):
            raise BadRequest("conversationHistory has an invalid message")

    # 新しいほうから MAX_HISTORY_MESSAGES 件だけ使う。
    # 会話はユーザーの発言から始める必要があるので、先頭の assistant は捨てる
    history = conversation_history[-MAX_HISTORY_MESSAGES:]
    while history and history[0]["role"] != "user":
        history = history[1:]

    return message, history


def lambda_handler(event, context):
    try:
        # event には、ログインのトークン（Authorization ヘッダー）やメールアドレスが
        # 含まれるため、ログにはそのまま書かない

        # リクエストボディの解析
        message, conversation_history = parse_request(event)

        print("Using Gemini model:", GEMINI_MODEL)

        # 会話履歴を使用
        messages = conversation_history.copy()

        # ユーザーメッセージを追加
        messages.append({
            "role": "user",
            "content": message
        })

        assistant_response = invoke_gemini(messages)

        # アシスタントの応答を会話履歴に追加
        messages.append({
            "role": "assistant",
            "content": assistant_response
        })

        # 成功レスポンスの返却
        return make_response(200, {
            "success": True,
            "response": assistant_response,
            "conversationHistory": messages
        })

    except BadRequest as error:
        print("Bad request:", str(error))
        return make_response(400, {
            "success": False,
            "error": str(error)
        })

    except Exception as error:
        # 詳しい内容はログにだけ書く（ロールの ARN などを画面に返さない）
        print("Error:", str(error))
        return make_response(500, {
            "success": False,
            "error": "Internal server error"
        })
