import os
import re
import logging
from PlayRequest import SearchResult  # Keep only SearchResult since we don't need FastAPI
from youtubesearchpython import VideosSearch
import google.generativeai as genai
from dotenv import load_dotenv
import spotipy
from spotipy.oauth2 import SpotifyClientCredentials

# Streamlit imports
import streamlit as st

load_dotenv()

# Gemini AI
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# Spotify credentials
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
spotify = None
if SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET:
    spotify_auth = SpotifyClientCredentials(client_id=SPOTIFY_CLIENT_ID, client_secret=SPOTIFY_CLIENT_SECRET)
    spotify = spotipy.Spotify(auth_manager=spotify_auth)


# --- Helper Functions ---

def clean_prompt_with_gemini(prompt: str) -> str:
    try:
        model = genai.GenerativeModel("gemini-2.5-pro")
        response = model.generate_content(
            f"Extract the song title and artist from: '{prompt}'. Return format 'Song Title - Artist'."
        )
        return response.text.strip()
    except Exception as ex:
        logging.error("Gemini error: %s", ex)
        return clean_prompt_fallback(prompt)


def clean_prompt_fallback(prompt: str) -> str:
    t = prompt.lower()
    t = re.sub(r"\b(play|please|song|track)\b", "", t)
    t = re.sub(r"\s+by\s+", " - ", t)
    t = re.sub(r"[^a-z0-9\-\s]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t.title()


def search_youtube(query: str) -> SearchResult:
    search = VideosSearch(query, limit=1)
    result = search.result().get("result")
    if not result:
        st.error("No YouTube results found")
        return None
    r = result[0]
    return SearchResult(
        title=r.get("title"),
        link=r.get("link"),
        duration=r.get("duration"),
        channel=(r.get("channel") or {}).get("name"),
    )


def search_spotify(query: str) -> SearchResult:
    if not spotify:
        st.error("Spotify credentials not configured")
        return None
    results = spotify.search(q=query, type="track", limit=1)
    items = results.get("tracks", {}).get("items", [])
    if not items:
        st.error("No Spotify results found")
        return None
    track = items[0]
    return SearchResult(
        title=track["name"],
        link=track["external_urls"]["spotify"],
        duration=str(int(track["duration_ms"] / 1000)) + "s",
        channel=", ".join([artist["name"] for artist in track["artists"]])
    )


# --- Streamlit Frontend ---

def streamlit_app():
    st.set_page_config(page_title="🎵 LLM Music Player", layout="centered")
    st.title("🎵 LLM Music Player (Streamlit)")

    prompt = st.text_input("Enter a song request:")
    prefer = st.selectbox("Prefer platform:", ["youtube", "spotify"])
    play_button = st.button("Play")

    if play_button and prompt.strip():
        st.info("Processing your request...")
        try:
            query = clean_prompt_with_gemini(prompt) if GEMINI_API_KEY else clean_prompt_fallback(prompt)

            if prefer == "spotify":
                song = search_spotify(query)
            else:
                song = search_youtube(query)

            if song:
                st.subheader(song.title)
                st.write(f"Artist/Channel: {song.channel}")
                st.write(f"Duration: {song.duration}")
                st.markdown(f"[Open in {prefer.title()}]({song.link})")

                # Embed YouTube or Spotify
                if prefer == "youtube":
                    video_id = song.link.split("v=")[-1].split("&")[0]
                    st.video(f"https://www.youtube.com/embed/{video_id}")
                elif prefer == "spotify":
                    track_id = song.link.split("/")[-1].split("?")[0]
                    embed_url = f"https://open.spotify.com/embed/track/{track_id}"
                    st.components.v1.iframe(embed_url, width=400, height=80)

        except Exception as e:
            st.error(f"Failed to fetch song: {e}")


if __name__ == "__main__":
    streamlit_app()
