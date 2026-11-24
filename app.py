from flask import Flask, request, redirect
from shortener import link_to_short, check_code

app = Flask(__name__)

@app.route("/shorten", methods=["POST"])
def shorten():
    url = request.form.get("url")
    if not url:
            return f"No url given!", 400
    try:
        code = link_to_short(url)
    except ValueError as val:
        return f"Url Error: {val}", 400
    except RuntimeError as run:
        return f"Runtime Error: {run}", 500
    return f"Your short code is : {code}", 200

@app.route("/<code>", methods=["GET"])
def getcode(code):
    url, code_in = check_code(code)
    if code_in:
        return redirect(url)
    else:
         return f"Code not found!", 404