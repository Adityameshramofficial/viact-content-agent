"""viact.ai Content Generation Agent — Streamlit UI"""
import os
import sys
import json
import tempfile

import streamlit as st

# ── Load secrets (works both locally and on Streamlit Cloud) ──────────────────
# Local: reads from .env file
# Streamlit Cloud: reads from the Secrets manager in the dashboard
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

try:
    for _k, _v in st.secrets.items():
        if isinstance(_v, str):
            os.environ[_k] = _v
except Exception:
    pass

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "tools"))

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="viact.ai Content Agent",
    page_icon="🏗️",
    layout="wide",
)

# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div style='background: linear-gradient(90deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
            padding: 2rem; border-radius: 12px; margin-bottom: 2rem;'>
    <h1 style='color: white; margin: 0; font-size: 2rem;'>🏗️ viact.ai Content Agent</h1>
    <p style='color: #a0aec0; margin: 0.5rem 0 0 0;'>
        Auto-generate LinkedIn · Twitter · Instagram · Blog content — powered by Gemini 2.5 Flash (free)
    </p>
</div>
""", unsafe_allow_html=True)

# ── Input section ─────────────────────────────────────────────────────────────
st.subheader("1. Provide your input")

input_type = st.radio(
    "Input type",
    ["💬 Topic Brief", "🌐 URL", "📄 Document"],
    horizontal=True,
)

brief = None
source_label = ""

if input_type == "💬 Topic Brief":
    brief_text = st.text_area(
        "Describe the topic or campaign",
        placeholder="e.g. viact.ai AI-powered danger zone detection reduces construction fatalities by 95%...",
        height=120,
    )
    if brief_text.strip():
        brief = brief_text.strip()
        source_label = "topic brief"

elif input_type == "🌐 URL":
    url = st.text_input("Paste a URL to scrape", placeholder="https://viact.ai/ppe-detection")
    if url.strip():
        source_label = url.strip()

elif input_type == "📄 Document":
    uploaded = st.file_uploader("Upload a .txt, .pdf, or .docx file", type=["txt", "pdf", "docx"])
    if uploaded:
        source_label = uploaded.name

# ── Generate button ───────────────────────────────────────────────────────────
st.subheader("2. Generate content")

col_btn, col_push = st.columns([1, 1])
generate_clicked = col_btn.button("⚡ Generate Content", type="primary", use_container_width=True)
push_clicked = col_push.button(
    "📊 Push to Google Sheets",
    use_container_width=True,
    disabled="generated_content" not in st.session_state,
)

# ── Generation logic ──────────────────────────────────────────────────────────
if generate_clicked:
    ready = False

    if input_type == "💬 Topic Brief":
        if not brief:
            st.error("Please enter a topic brief.")
        else:
            ready = True

    elif input_type == "🌐 URL":
        if not url.strip():
            st.error("Please enter a URL.")
        else:
            ready = True

    elif input_type == "📄 Document":
        if not uploaded:
            st.error("Please upload a document.")
        else:
            ready = True

    if ready:
        with st.spinner("Running pipeline..."):
            try:
                # Step 1: Resolve brief
                if input_type == "🌐 URL":
                    from scrape_url import scrape
                    with st.status("Scraping URL..."):
                        data = scrape(url.strip())
                        brief = data["title"] + ". " + data["body"]
                        st.write(f"Scraped: **{data['title']}** ({len(brief)} chars)")

                elif input_type == "📄 Document":
                    from parse_doc import parse
                    with st.status("Parsing document..."):
                        suffix = "." + uploaded.name.rsplit(".", 1)[-1]
                        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                            tmp.write(uploaded.read())
                            tmp_path = tmp.name
                        data = parse(tmp_path)
                        brief = data["text"]
                        os.unlink(tmp_path)
                        st.write(f"Parsed: **{uploaded.name}** ({len(brief)} chars)")

                # Step 2: Generate content
                from generate_content import generate
                with st.status("Generating with Gemini 2.5 Flash..."):
                    content = generate(brief)
                    st.write("Content generated for all 4 platforms.")

                st.session_state["generated_content"] = content
                st.session_state["source_label"] = source_label
                st.success("Content generated! Scroll down to preview.")
                st.rerun()

            except Exception as e:
                st.error(f"Error: {e}")

# ── Push to Sheets logic ──────────────────────────────────────────────────────
if push_clicked and "generated_content" in st.session_state:
    with st.spinner("Writing to Google Sheets..."):
        try:
            from push_to_sheets import push
            content = st.session_state["generated_content"]
            rows = push(content, input_source=st.session_state.get("source_label", ""), image_url="")
            sheet_id = os.getenv("SHEET_ID", "")
            sheet_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}"
            st.success(f"✅ {rows} rows written to Google Sheets!")
            st.markdown(f"[Open Sheet ↗]({sheet_url})", unsafe_allow_html=False)
        except Exception as e:
            st.error(f"Sheets error: {e}")

# ── Content preview ───────────────────────────────────────────────────────────
if "generated_content" in st.session_state:
    content = st.session_state["generated_content"]
    st.divider()
    st.subheader("3. Preview generated content")

    tab_li, tab_tw, tab_ig, tab_bl, tab_img = st.tabs(
        ["💼 LinkedIn", "🐦 Twitter / X", "📸 Instagram", "✍️ Blog", "🖼️ Image Prompt"]
    )

    with tab_li:
        li = content.get("linkedin", {})
        st.text_area("Post copy", li.get("copy", ""), height=250, key="li_copy")
        st.write("**Hashtags:** " + "  ".join(f"`#{h}`" for h in li.get("hashtags", [])))
        if st.button("📋 Copy LinkedIn", key="copy_li"):
            st.toast("Copied to clipboard hint: select text and Ctrl+C")

    with tab_tw:
        tw = content.get("twitter", {})
        copy_text = tw.get("copy", "")
        char_count = len(copy_text)
        st.text_area(
            f"Tweet ({char_count}/280 chars)",
            copy_text,
            height=120,
            key="tw_copy",
        )
        if char_count > 280:
            st.warning("⚠️ Tweet exceeds 280 characters — trim before posting.")
        st.write("**Hashtags:** " + "  ".join(f"`#{h}`" for h in tw.get("hashtags", [])))

    with tab_ig:
        ig = content.get("instagram", {})
        st.text_area("Caption", ig.get("copy", ""), height=200, key="ig_copy")
        st.write("**Hashtags:** " + "  ".join(f"`#{h}`" for h in ig.get("hashtags", [])))

    with tab_bl:
        bl = content.get("blog", {})
        st.text_input("Title", bl.get("title", ""), key="bl_title")
        st.text_area("Body (Markdown)", bl.get("copy", ""), height=400, key="bl_body")
        with st.expander("Preview rendered blog"):
            st.markdown(f"## {bl.get('title', '')}\n\n{bl.get('copy', '')}")

    with tab_img:
        img_prompt = content.get("image_prompt", "")
        st.text_area(
            "Image generation prompt (use in Midjourney / DALL-E / Nano Banana)",
            img_prompt,
            height=150,
            key="img_prompt",
        )
        st.info("Copy this prompt into your image generation tool to create a matching visual.")

    # ── Raw JSON expander ──────────────────────────────────────────────────────
    with st.expander("🔍 Raw JSON output"):
        st.json(content)

    # ── Clear button ───────────────────────────────────────────────────────────
    st.divider()
    if st.button("🗑️ Clear & start over"):
        del st.session_state["generated_content"]
        del st.session_state["source_label"]
        st.rerun()
