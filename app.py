from a2wsgi import ASGIMiddleware
from flask import Flask, render_template, request, jsonify
import requests
import os
from duckduckgo_search import DDGS
from playwright.sync_api import sync_playwright
import re

app = Flask(__name__)

# Wrapping Flask app with ASGIMiddleware for ASGI support
wsgi_app = ASGIMiddleware(app)

FASTAPI_URL = "https://llm.royalcapitalbd.com/generate"
API_KEY = os.getenv("API_KEY", "dipankar")  # Fetch API key from environment
GOOGLE_API_KEY = "Your API KEY"
GOOGLE_API_KEY_2="Your API KEY"
SEARCH_ENGINE_ID = "34662462dd65d4119" 
SEARCH_ENGINE_ID_2 = "f4d8371e7ae894679" # Your Custom Search Engine ID

def WebSearch(query):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36"
        )
        page = context.new_page()
        page.goto(f"https://www.google.com/search?q={query}", timeout=60000)
        page.wait_for_selector("h3")  # Wait for search results to load

        # Extract search result titles
        results = [title.inner_text() for title in page.locator("h3").all()]
        browser.close()
        return results

def fetch_duckduckgo_results(query):
    try:
        results = DDGS().text(query, max_results=3)
        sources = []
        context = ""
        for result in results:
            title = result.get("title", "No title")
            link = result.get("href", "#")
            snippet = result.get("body", "No snippet available.")
            context += f"{title}: {snippet}\n"
            sources.append({"title": title, "link": link})
        return context, sources
    except Exception as e:
        print(f"Error fetching DuckDuckGo search results: {e}")
    return "", []


def fetch_google_results(query, max_results=10):
    try:
        url = (
            f"https://www.googleapis.com/customsearch/v1?"
            f"q={query}&key={GOOGLE_API_KEY}&cx={SEARCH_ENGINE_ID}"
            f"&num={min(max_results, 10)}&lr=lang_en&gl=US"
        )

        response = requests.get(url)
        results = response.json()

        if "error" in results:
            print(f"Google API Error: {results['error']['message']}")
            return "", []

        sources = []
        context = ""

        # Extract keywords from query dynamically
        query_keywords = set(re.findall(r'\b\w+\b', query.lower()))  

        if "items" in results:
            for item in results["items"]:
                title = item.get("title", "No title")
                link = item.get("link", "#")
                snippet = item.get("snippet", "No snippet available.")

                # Check if snippet contains any words from the original query
                snippet_words = set(re.findall(r'\b\w+\b', snippet.lower()))
                relevance_score = len(query_keywords & snippet_words)

                if relevance_score > 0:  # Only keep relevant results
                    context += f"{title}: {snippet}\n"
                    sources.append({"title": title, "link": link})

        return context, sources

    except requests.exceptions.RequestException as e:
        print(f"Network Error: {e}")
    except Exception as e:
        print(f"Error fetching Google search results: {e}")

    return "", []

def fetch_google_results_2(query, max_results=3):
    try:
        url = f"https://www.googleapis.com/customsearch/v1?q={query}&key={API_KEY}&cx={SEARCH_ENGINE_ID}"
        response = requests.get(url)
        results = response.json()

        sources = []
        context = ""

        if "items" in results:
            for item in results["items"][:max_results]:
                title = item.get("title", "No title")
                link = item.get("link", "#")
                snippet = item.get("snippet", "No snippet available.")
                
                context += f"{title}: {snippet}\n"
                sources.append({"title": title, "link": link})

        return context, sources
    except Exception as e:
        print(f"Error fetching Google search results: {e}")
        return "", []

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/generate", methods=["POST"])
def generate():
    prompt = request.form.get("prompt")

    # search_context=WebSearch(prompt)
    duckduckgo_context, duckduckgo_sources = fetch_duckduckgo_results(prompt)
    google_context, google_sources = fetch_google_results(prompt)
    google_context_2, google_sources_2 = fetch_google_results_2(prompt)


    combind_result= "hi" #google_context + google_context_2
    if not prompt:
        return jsonify({"error": "Please enter a prompt."}), 400

    if not API_KEY:
        return jsonify({"error": "API key is required."}), 400

    try:
        # Send prompt as JSON in the body of the POST request


        response = requests.post(
            FASTAPI_URL,
            params = {
                "prompts": (
                    f"You are a good AI expart based on Bangladesh, prioritizing Royal Capital Ltd. Yoir name is Royal Brain.Try to provide resource date and time. If data is unavailable, expand to other credible sources. Provide structured responses with bullet points or tables. Ensure accuracy, avoid outdated info, and clarify gaps."
                    f"Make the answer organized way. {prompt}\n\nAdditional Context:\n{google_context}"
                )
            },

            headers={"x-api-key": API_KEY}
            )

        # Check if the response status code is not 200 (OK)
        if response.status_code != 200:
            return jsonify({"error": response.text.replace("As of my knowledge cutoff in October 2023","")}), response.status_code
        # Parse FastAPI response
        llm_response = response.json()

        # file_path = r"C:\temp\demofile2.txt"

        # try:
        #     with open(file_path, "w", encoding="utf-8") as f:
        #         #f.write("Write Here")  # Use `write()` instead of `writelines()`
        #         f.write(f"Google Content 1: {llm_response}\n\nGoogle Content 2: {google_context_2}")
        #     print(f"File successfully written at {file_path}")
        # except Exception as e:
        #     print(f"Error writing file: {e}")



        # llm_response["message"] =google_context
        # llm_response["message"] +=google_context_2
        return jsonify({
            "message": llm_response.get("message", "No response").replace("As of my knowledge cutoff in October 2023,",""),
            "sources": google_sources
        })

    except requests.exceptions.RequestException as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(wsgi_app, host="0.0.0.0", port=5000)
