import base64, gzip
def dump(tag, b):
    s = base64.b64encode(gzip.compress(b, 9)).decode()
    print("BEGIN-" + tag)
    for i in range(0, len(s), 4000): print("D:" + s[i:i+4000])
    print("END-" + tag)
dump("edition3.md", open("preview.md", "rb").read())
dump("names3.json", open("data/names_en.json", "rb").read())
dump("index3.json", open("data/report_index.json", "rb").read())
