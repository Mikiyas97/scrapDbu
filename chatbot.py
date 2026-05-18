"""
DBU Chatbot — AI-powered Q&A over scraped DBU news posts
==========================================================
Uses TF-IDF vectorization + cosine similarity to find the most
relevant posts for any user question. Served via Flask.

Run:  python chatbot.py
Open: http://localhost:5000
"""

from flask import Flask, request, jsonify, send_from_directory
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re
import os

app = Flask(__name__, static_folder="static")

# =========================================================
# LOAD & INDEX POSTS
# =========================================================

posts = []          # list of dicts: {number, title, date, url, intro, content}
vectorizer = None   # TF-IDF vectorizer
tfidf_matrix = None # TF-IDF matrix


def load_posts(filepath="dbu_posts.txt"):
    """Parse the scraped dbu_posts.txt into structured records."""
    global posts

    if not os.path.exists(filepath):
        print(f"ERROR: {filepath} not found! Run main.py first to scrape posts.")
        return

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Split by the separator line
    raw_blocks = content.split("=" * 90)

    for block in raw_blocks:
        block = block.strip()
        if not block:
            continue

        post = {
            "number": "",
            "title": "",
            "date": "",
            "url": "",
            "intro": "",
            "content": ""
        }

        lines = block.split("\n")

        for i, line in enumerate(lines):
            line_stripped = line.strip()

            if line_stripped.startswith("POST "):
                post["number"] = line_stripped.replace("POST ", "").strip()

            elif line_stripped.startswith("TITLE: "):
                post["title"] = line_stripped.replace("TITLE: ", "", 1).strip()

            elif line_stripped.startswith("DATE: "):
                post["date"] = line_stripped.replace("DATE: ", "", 1).strip()

            elif line_stripped.startswith("URL: "):
                post["url"] = line_stripped.replace("URL: ", "", 1).strip()

            elif line_stripped.startswith("INTRO: "):
                post["intro"] = line_stripped.replace("INTRO: ", "", 1).strip()

            elif line_stripped == "DATA:":
                # Everything after DATA: is content
                post["content"] = "\n".join(lines[i + 1:]).strip()
                break

        if post["title"] or post["content"]:
            posts.append(post)

    print(f"Loaded {len(posts)} posts from {filepath}")


def build_index():
    """Build TF-IDF index over all posts for fast similarity search."""
    global vectorizer, tfidf_matrix

    if not posts:
        print("No posts to index!")
        return

    # Combine title + intro + content for each post as the searchable document
    documents = []
    for p in posts:
        doc = f"{p['title']} {p['intro']} {p['content']}"
        # Clean up any leftover HTML tags
        doc = re.sub(r"<[^>]+>", " ", doc)
        doc = re.sub(r"\s+", " ", doc).strip()
        documents.append(doc)

    vectorizer = TfidfVectorizer(
        stop_words="english",
        max_features=10000,
        ngram_range=(1, 2),   # unigrams + bigrams for better matching
        min_df=1,
        max_df=0.95
    )

    tfidf_matrix = vectorizer.fit_transform(documents)
    print(f"TF-IDF index built: {tfidf_matrix.shape[0]} docs × {tfidf_matrix.shape[1]} features")


# =========================================================
# SEARCH ENGINE
# =========================================================

def search_posts(query, top_k=5):
    """
    Search for the most relevant posts using TF-IDF cosine similarity.
    Returns top_k results with scores.
    """
    if vectorizer is None or tfidf_matrix is None:
        return []

    query_clean = re.sub(r"<[^>]+>", " ", query)
    query_vec = vectorizer.transform([query_clean])

    similarities = cosine_similarity(query_vec, tfidf_matrix).flatten()

    # Get top-k indices sorted by similarity (descending)
    top_indices = similarities.argsort()[::-1][:top_k]

    results = []
    for idx in top_indices:
        score = float(similarities[idx])
        if score < 0.01:
            continue  # Skip irrelevant results

        p = posts[idx]

        # Truncate content for the response
        content_preview = p["content"][:600]
        if len(p["content"]) > 600:
            content_preview += "..."

        results.append({
            "number": p["number"],
            "title": p["title"],
            "date": p["date"],
            "url": p["url"],
            "intro": p["intro"],
            "content": content_preview,
            "score": round(score, 4)
        })

    return results


def generate_answer(query, results):
    """
    Generate a natural-language answer from the search results.
    This is a rule-based approach (no external LLM needed).
    """
    if not results:
        return {
            "answer": "I couldn't find any relevant information about that in DBU's news posts. Try rephrasing your question or using different keywords.",
            "sources": []
        }

    # Build a contextual answer
    top = results[0]
    answer_parts = []

    if len(results) == 1:
        answer_parts.append(f"I found one relevant post about this topic:")
    else:
        answer_parts.append(f"I found {len(results)} relevant post{'s' if len(results) > 1 else ''} about this topic.")

    answer_parts.append("")
    answer_parts.append(f"**{top['title']}**")

    if top["date"]:
        answer_parts.append(f"📅 {top['date']}")

    answer_parts.append("")

    # Use intro if available, otherwise use content preview
    if top["intro"]:
        intro_clean = re.sub(r"<[^>]+>", "", top["intro"]).strip()
        if intro_clean:
            answer_parts.append(intro_clean)
            answer_parts.append("")

    content_clean = re.sub(r"<[^>]+>", "", top["content"]).strip()
    if content_clean:
        answer_parts.append(content_clean)

    sources = []
    for r in results:
        sources.append({
            "title": r["title"],
            "url": r["url"],
            "date": r["date"],
            "score": r["score"]
        })

    return {
        "answer": "\n".join(answer_parts),
        "sources": sources
    }


# =========================================================
# FLASK ROUTES
# =========================================================

@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/api/chat", methods=["POST"])
def chat():
    """Handle chat messages from the frontend."""
    data = request.get_json()
    query = data.get("message", "").strip()

    if not query:
        return jsonify({"error": "Empty message"}), 400

    results = search_posts(query, top_k=5)
    response = generate_answer(query, results)

    return jsonify(response)


@app.route("/api/stats")
def stats():
    """Return chatbot statistics."""
    return jsonify({
        "total_posts": len(posts),
        "index_features": tfidf_matrix.shape[1] if tfidf_matrix is not None else 0,
        "status": "ready" if posts else "no_data"
    })


@app.route("/api/search", methods=["GET"])
def search():
    """Direct search endpoint."""
    query = request.args.get("q", "").strip()
    top_k = int(request.args.get("limit", 5))

    if not query:
        return jsonify({"error": "No query provided"}), 400

    results = search_posts(query, top_k=min(top_k, 20))
    return jsonify({"query": query, "results": results})


# =========================================================
# STARTUP
# =========================================================

if __name__ == "__main__":
    print("=" * 60)
    print("DBU CHATBOT — Starting up...")
    print("=" * 60)

    load_posts()
    build_index()

    print(f"\n>>> Chatbot ready at: http://localhost:5000\n")

    app.run(debug=True, host="0.0.0.0", port=5000)
