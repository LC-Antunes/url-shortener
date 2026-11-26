from flask import Flask, request, redirect, g
from shortener import link_to_short, check_code, initdb
import sqlite3

# app startup
app = Flask(__name__)
DATABASE = "urls.db"

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
    
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

with app.app_context():
    initdb(get_db())

@app.route("/shorten", methods=["POST"])
def shorten():
    url = request.form.get("url")
    if not url:
            return f"No url given!", 400
    try:
        code = link_to_short(url, get_db())
    except ValueError as val:
        return f"Url Error: {val}", 400
    except RuntimeError as run:
        return f"Runtime Error: {run}", 500
    return f"Your short code is : {code}", 200

@app.route("/<code>", methods=["GET"])
def getcode(code):
    url, code_in = check_code(code, get_db())
    if code_in:
        return redirect(url)
    else:
         return f"Code not found!", 404