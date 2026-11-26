import hashlib, base64, sqlite3
from urllib.parse import urlsplit

N = 7
# First work on making the endpoint for the url
# GYAAAAAHHHHAAAAAAAAAA!!!!

def normalize_url(raw_url):
    # probably put this in a try catch so that errors dont just break the code.
    common_ports = [80, 443]
    strip_url = raw_url.strip()
    # check for whitespace or control characters after strip
    if (not str.isprintable(strip_url)) or (" " in strip_url):
        raise ValueError("Cannot contain headerinjections or whitespace within url")
    # make url object
    url_obj = urlsplit(strip_url)
    parsed_scheme = url_obj.scheme # maybe ask user for scheme if they dont specify? for now reject.
    parsed_hostname = url_obj.hostname
    parsed_port = url_obj.port
    # check validity of url
    if (parsed_scheme == strip_url) or (parsed_hostname is None) or (parsed_scheme not in ["https", "http"]):
        raise ValueError("Not a valid URL")
    # check if ports and schemes are valid/default
    if parsed_port is None:
        parsed_port = ""
    elif parsed_scheme == "https" and parsed_port == 443:
        parsed_port = ""
    elif parsed_scheme == "http" and parsed_port == 80:
        parsed_port = ""
    else:
        parsed_port = ":" + str(parsed_port)
    parsed_path = url_obj.path
    if parsed_path == "":
        parsed_path = "/"
    parsed_query = url_obj.query
    if parsed_query != "":
        parsed_query = "?" + parsed_query
    else:
        parsed_query = ""
    parsed_frag = url_obj.fragment
    if parsed_frag != "":
        parsed_frag = "#" + parsed_frag
    else:
        parsed_frag = ""
    
    # print(parsed_scheme + "://" + parsed_hostname + str(parsed_port) + parsed_path + parsed_query + parsed_frag)
    normal_url = parsed_scheme + "://" + parsed_hostname + parsed_port + parsed_path + parsed_query + parsed_frag
    return normal_url
    # pass

def url_to_hash_to_code(clean_url, counter):
    encoded_text = clean_url.encode("utf-8")
    if counter != 0:
        encoded_text += str(counter).encode()
    encoded_hash = hashlib.sha256(encoded_text).digest()
    base64_bytes = base64.urlsafe_b64encode(encoded_hash)
    coded_string = base64_bytes.decode("utf-8")
    return coded_string[0:N] # return first N characters
    # pass

def add_pair_to_database(proced_url, code, db : sqlite3.Connection):
    counter = 1
    current_code = code
    dbres = db.execute("SELECT * FROM links WHERE code = ?", (current_code,))
    result = dbres.fetchone()
    while result is not None:
        if counter >= 64:
            raise RuntimeError("exceeded max hash retries")
        if result[1] == proced_url:
            return current_code
        current_code = url_to_hash_to_code(proced_url, counter)
        dbres = db.execute("SELECT * FROM links WHERE code = ?", (current_code,))
        result = dbres.fetchone()
        counter += 1
    db.execute("INSERT INTO links(code, url) VALUES (?, ?)", (current_code, proced_url))
    db.commit()
    return current_code
    # pass

# Master function that adds everything toegether
def link_to_short(url, db):
    # Add to dict when done
    # first normalize the url
    processed_url = normalize_url(url)
    # next convert the url to a short code (this may be a dedup, so only show the keyvalue pair when its successful)
    short_code = url_to_hash_to_code(processed_url, 0)
    # add link and code to dict via while loop counter
    actual_code = add_pair_to_database(processed_url, short_code, db)
    return actual_code
    pass

#check if a code is in the urldb
def check_code(code, db : sqlite3.Connection) -> tuple[str,bool]:
    dbres = db.execute("SELECT * FROM links WHERE code = ?", (code,))
    result = dbres.fetchone()
    if result:
        return result[1], True
    else:
        return "", False

# SQLite functionality
def initdb(db : sqlite3.Connection):
    db.execute("CREATE TABLE IF NOT EXISTS links(code TEXT PRIMARY KEY NOT NULL, url TEXT UNIQUE NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP NOT NULL) STRICT")

