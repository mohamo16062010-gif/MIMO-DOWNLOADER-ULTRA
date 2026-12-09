
from flask import Flask, request, Response, jsonify, send_from_directory
from urllib.parse import urlparse
import requests
import socket
import ipaddress

app = Flask(__name__)

MAX_SIZE = 200 * 1024 * 1024

def validate_url(url):
    try:
        parsed = urlparse(url)

        if parsed.scheme != "https" or not parsed.hostname:
            return False

        host = parsed.hostname

        if host.lower() in ("localhost",):
            return False

        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)

        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])
            if not ip.is_global:
                return False

        return True
    except Exception:
        return False


@app.route("/")
def home():
    return send_from_directory(".", "index.html")


@app.route("/download")
def download():
    url = request.args.get("url", "").strip()

    if not validate_url(url):
        return jsonify({"error": "الرابط غير مسموح أو غير صالح"}), 400

    try:
        response = requests.get(
            url,
            stream=True,
            timeout=20,
            allow_redirects=False
        )

        if response.status_code != 200:
            response.close()
            return jsonify({"error": "تعذر الوصول إلى الفيديو"}), 400

        content_type = response.headers.get("Content-Type", "").lower()
        if not content_type.startswith("video/"):
            response.close()
            return jsonify({"error": "الرابط لا يشير إلى فيديو مباشر"}), 400

        size = int(response.headers.get("Content-Length", "0"))
        if size > MAX_SIZE:
            response.close()
            return jsonify({"error": "حجم الفيديو أكبر من الحد المسموح"}), 413

        def stream():
            total = 0
            try:
                for chunk in response.iter_content(64 * 1024):
                    if not chunk:
                        continue
                    total += len(chunk)
                    if total > MAX_SIZE:
                        break
                    yield chunk
            finally:
                response.close()

        return Response(
            stream(),
            content_type=content_type,
            headers={
                "Content-Disposition": 'attachment; filename="mimo-video"'
            }
        )

    except requests.RequestException:
        return jsonify({"error": "تعذر تنزيل الفيديو من المصدر"}), 400


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)

