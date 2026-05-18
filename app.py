from flask import Flask, render_template
import os

app = Flask(__name__)

def load_posts(filepath="dbu_posts.txt"):
    """Parse the scraped dbu_posts.txt into a list of dictionaries."""
    posts = []
    if not os.path.exists(filepath):
        return posts

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    raw_blocks = content.split("=" * 90)

    for block in raw_blocks:
        block = block.strip()
        if not block:
            continue

        post = {
            "title": "",
            "date": "",
            "url": "",
            "intro": "",
            "content": ""
        }

        lines = block.split("\n")
        
        for i, line in enumerate(lines):
            line_stripped = line.strip()

            if line_stripped.startswith("TITLE: "):
                post["title"] = line_stripped.replace("TITLE: ", "", 1).strip()
            elif line_stripped.startswith("DATE: "):
                post["date"] = line_stripped.replace("DATE: ", "", 1).strip()
            elif line_stripped.startswith("URL: "):
                post["url"] = line_stripped.replace("URL: ", "", 1).strip()
            elif line_stripped.startswith("INTRO: "):
                post["intro"] = line_stripped.replace("INTRO: ", "", 1).strip()
            elif line_stripped == "DATA:":
                post["content"] = "\n".join(lines[i + 1:]).strip()
                break

        if post["title"]:
            posts.append(post)

    return posts

@app.route("/")
def index():
    # Load all scraped posts from the text file
    posts = load_posts()
    return render_template("index.html", posts=posts)

if __name__ == "__main__":
    print("Starting Flask app on http://localhost:5000")
    app.run(debug=True, host="0.0.0.0", port=5000)
