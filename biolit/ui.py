"""Look of the web app: tissue-toned page with floating 3D objects (static/*.webp, rendered in Blender for BioLit).

Only decoration and layout live here. The objects are aria-hidden, never catch clicks, and stop moving when the
visitor's system asks for reduced motion.
"""

from __future__ import annotations

import re

import streamlit as st

# name, class. Far objects are small and blurred, near ones large and cropped by the window edge.
OBJECTS = ["cell far f2", "collagen mid m1", "cell mid m2", "fibroblast mid m3", "spheroid mid m4",
           "scaffold near n1", "gel mid m5"]

EXAMPLES = [
    "How does cell electrospinning work, and do the cells remain viable afterwards?",
    "How do 3D bioprinting and electrospinning compare as methods for fabricating tissue engineering scaffolds?",
    "How do natural and synthetic biopolymers compare as scaffold materials for tissue engineering?",
    "Which cell sources are used in cell transplantation approaches for retinal degeneration, and why are scaffolds needed?",
]

CSS = """
<style>
:root { --ink:#3A1512; --soft:#6A2E22; --accent:#A63A22; --card:#FFF6F0; --line:#E9B79F; --ease:cubic-bezier(.23,1,.32,1); }
.stApp { background:
    radial-gradient(60vw 55vh at 12% 8%, #FBDCCB 0%, rgba(251,220,203,0) 70%),
    radial-gradient(55vw 60vh at 92% 88%, #E98D6E 0%, rgba(233,141,110,0) 72%),
    radial-gradient(45vw 50vh at 95% 5%, #F2AE93 0%, rgba(242,174,147,0) 70%),
    #F4BEA3; }
header[data-testid="stHeader"] { background:transparent !important; pointer-events:none; }
header[data-testid="stHeader"] * { pointer-events:none; } header[data-testid="stHeader"] :is(button, button *) { pointer-events:auto; }
[data-testid="stMainBlockContainer"] { max-width:820px; padding-top:4.5rem; padding-bottom:9rem; position:relative; z-index:1; }
/* the question box is an ordinary element pinned to the bottom: Streamlit's own bottom bar would jump to the end of
   every answer, and readers need its beginning */
.st-key-ask { position:fixed; left:0; right:0; bottom:0; width:auto !important; z-index:5; padding:1.6rem 1rem 3rem; pointer-events:none;
    align-items:center; }
.stApp:has(.bl-bg.calm) .st-key-ask { background:linear-gradient(to top, #EFA98A 0%, #EFA98A 50%, rgba(239,169,138,0) 100%); }
.st-key-ask.st-key-ask > * { width:min(788px,100%) !important; pointer-events:auto; }
::selection { background:#E98D6E; color:#3A1512; }

/* floating objects */
.bl-bg { position:fixed; inset:0; overflow:hidden; pointer-events:none; z-index:-1; }
.bl-bg img { position:absolute; max-width:none; height:auto; animation:bl-float 16s ease-in-out infinite alternate;
    transition:opacity .6s var(--ease); will-change:transform; }
.bl-bg .far { filter:blur(5px); opacity:.55; animation-duration:26s; }
.bl-bg .mid { filter:drop-shadow(0 26px 26px rgba(140,48,24,.22)); }
.bl-bg .near { filter:drop-shadow(0 44px 40px rgba(140,48,24,.28)); animation-duration:21s; }
.bl-bg .f2 { width:130px; right:24%; top:5%; --r:-18deg; animation-delay:-9s; }
.bl-bg .m1 { width:min(35vw,540px); left:-7vw; top:-3vh; --a:-24deg; --r:-18deg; --y:20px; }
.bl-bg .m2 { width:min(23vw,360px); right:-3.5vw; top:8vh; --r:9deg; --y:-28px; animation-delay:-5s; }
.bl-bg .m3 { width:min(20vw,310px); left:1.5vw; top:41vh; --r:-14deg; --y:-24px; animation-delay:-11s; }
.bl-bg .m4 { width:min(17vw,260px); right:4vw; top:50vh; --r:22deg; --y:22px; animation-delay:-3s; }
.bl-bg .n1 { width:min(30vw,470px); left:-9vw; bottom:-17vh; --r:7deg; --y:-18px; animation-delay:-8s; }
.bl-bg .m5 { width:min(17vw,250px); right:-4vw; bottom:-5vh; --r:-10deg; --y:-26px; animation-delay:-13s; }
@keyframes bl-float { from { transform:translate3d(0,0,0) rotate(var(--a,0deg)); }
    to { transform:translate3d(10px,var(--y,-20px),0) rotate(calc(var(--a,0deg) + var(--r,8deg))); } }
.bl-bg.calm .far, .bl-bg.calm .m3, .bl-bg.calm .m4 { opacity:0; }
.bl-bg.calm img { opacity:.8; }
.bl-bg.calm .m1 { left:-15vw; } .bl-bg.calm .m2 { right:-11vw; } .bl-bg.calm .n1 { left:-14vw; }

/* opening */
.bl-hero { text-align:center; padding:9vh 0 1.4rem; }
.bl-hero h1 { font-family:Bricolage,sans-serif; font-weight:700; font-size:clamp(2.9rem,7.2vw,5.6rem); line-height:.98;
    letter-spacing:-.045em; color:var(--ink); margin:0; padding:0; text-wrap:balance; }
.bl-hero p { font-size:clamp(1.05rem,1.6vw,1.28rem); line-height:1.5; color:var(--ink); max-width:46ch; margin:1.3rem auto 0;
    text-wrap:balance; }
.st-key-new_chat { position:fixed; top:12px; left:206px; width:auto !important; z-index:1000000; }
.st-key-new_chat button { border-radius:999px; background:var(--card); border:0; box-shadow:0 6px 18px rgba(140,48,24,.18); }
[data-testid="stExpandSidebarButton"] { width:auto !important; padding:.45rem .9rem !important; border-radius:999px; background:var(--card) !important;
    box-shadow:0 6px 18px rgba(140,48,24,.18); color:var(--ink) !important; }
[data-testid="stExpandSidebarButton"]::after { content:"Your questions"; margin-left:.4rem; font:500 .9rem Figtree,sans-serif; white-space:nowrap; }
.bl-note { position:fixed; left:0; right:0; bottom:0; z-index:6; margin:0; padding:.35rem 1rem .75rem; text-align:center;
    font-size:.82rem !important; line-height:1.35 !important; color:var(--ink); pointer-events:none; }

/* example questions */
[class*="st-key-ex_"] button { width:100%; height:100%; min-height:6.6rem; justify-content:flex-start; text-align:left;
    background:rgba(255,246,240,.9); border:1px solid rgba(255,255,255,.75); border-radius:20px; padding:.95rem 1.15rem;
    color:var(--ink); box-shadow:0 10px 26px rgba(140,48,24,.13); transition:transform .16s var(--ease), box-shadow .16s var(--ease), background-color .16s; }
[class*="st-key-ex_"] button * { white-space:normal !important; overflow:visible !important; text-overflow:clip !important; }
[class*="st-key-ex_"] button p { font-size:.98rem; line-height:1.4; font-weight:500; text-align:left; }
@media (hover:hover) and (pointer:fine) { [class*="st-key-ex_"] button:hover { transform:translateY(-3px); background:#fff;
    color:var(--accent); box-shadow:0 18px 34px rgba(140,48,24,.2); } }
[class*="st-key-ex_"] button:active { transform:scale(.98); }
button:focus-visible, a:focus-visible, summary:focus-visible { outline:3px solid var(--accent) !important; outline-offset:2px; }

/* question box */
[data-testid="stChatInput"] > div { background:#FFFBF8 !important; border:1px solid rgba(255,255,255,.9) !important; border-radius:26px !important;
    box-shadow:0 16px 40px rgba(140,48,24,.22); }
[data-testid="stChatInput"]:focus-within > div { border-color:var(--accent) !important; }
[data-testid="stChatInput"] textarea { color:var(--ink); font-size:1.05rem; caret-color:var(--accent); }
[data-testid="stChatInput"] textarea::placeholder { color:#7E4B3E; opacity:1; }

/* conversation */
[data-testid="stChatMessage"] { background:rgba(255,246,240,.96); border-radius:24px; padding:1.4rem 1.6rem; gap:1rem;
    box-shadow:0 14px 38px rgba(140,48,24,.14); }
[data-testid="stChatMessage"]:has(.bl-user) { background:var(--ink); box-shadow:none; width:fit-content; max-width:85%;
    margin-left:auto; padding:.85rem 1.3rem; border-radius:24px 24px 6px 24px; }
[data-testid="stChatMessage"]:has(.bl-user) > div:first-child { display:none; }
[data-testid="stChatMessage"]:has(.bl-user) p { color:#FFF1E8; font-weight:500; }
[data-testid="stElementContainer"]:has(.bl-user), [data-testid="stElementContainer"]:has(.bl-bg) { position:absolute; height:0; }
[data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li { line-height:1.65; }
[data-testid="stChatMessage"] img { border-radius:0; background:none; }
[data-testid="stChatMessage"] [data-testid="stExpander"] details { background:#FFFDFB; border-color:var(--line); }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color:var(--soft) !important; opacity:1; }
[data-testid="stChatMessage"] code { color:var(--soft); background:#FBE3D6; }
[data-testid="stChatMessage"] { scroll-margin-top:4.2rem; }
[data-testid="stAlertContainer"] { background:#FADCCD; color:var(--ink); border-radius:16px; }
[data-testid="stAlertContainer"] * { color:var(--ink); }
[data-testid="stSidebar"] { background:#FFF3EB; }

@media (min-width:761px) {   /* side panel open: move the pinned parts over with the page */
    .stApp:not(:has([data-testid="stExpandSidebarButton"])) :is(.st-key-ask, .bl-note) { left:300px; }
    .stApp:not(:has([data-testid="stExpandSidebarButton"])) .st-key-new_chat { left:320px; }
}
@media (max-width:1180px) { .bl-bg.calm img { opacity:.28; } }
@media (max-width:760px) {
    [data-testid="stMainBlockContainer"] { padding-top:3.8rem; }
    .bl-hero { padding-top:11vh; }
    .stApp:not(:has(.bl-bg.calm)) .st-key-ex_3 { display:none; }
    .bl-bg .m3, .bl-bg .m4, .bl-bg .far { display:none; }
    .bl-bg .m1 { width:62vw; left:-20vw; top:2vh; } .bl-bg .m2 { width:42vw; right:-12vw; top:7vh; }
    .bl-bg .n1 { width:58vw; left:-24vw; bottom:-6vh; } .bl-bg .m5 { width:38vw; right:-14vw; bottom:9vh; }
    [class*="st-key-ex_"] button { min-height:0; padding:.75rem 1rem; }
    [data-testid="stChatMessage"] { padding:1.15rem; }
    [data-testid="stChatMessage"]:not(:has(.bl-user)) > img:first-child, [data-testid="stChatMessage"]:not(:has(.bl-user)) > div:first-child:not([data-testid="stChatMessageContent"]) { display:none; }
    [data-testid="stExpandSidebarButton"]::after { content:"Questions"; }   /* leaves room for the host's own icons */
    .st-key-new_chat { left:146px; }
    .st-key-ask { padding-bottom:4.1rem; }
    .bl-note { text-align:left; padding:.2rem 112px .5rem 1rem; font-size:.72rem !important; }  /* the free host puts its badge bottom right */
}
@media (prefers-reduced-motion:reduce) { .bl-bg img { animation:none; transform:rotate(var(--a,0deg)); } }
</style>
"""


def page(calm: bool, papers: int | str) -> None:
    """Styles, floating objects, and the always-visible notice. `calm` = a conversation is open."""
    imgs = "".join(f'<img class="{o.split(" ", 1)[1]}" src="app/static/{o.split()[0]}.webp" alt="">' for o in OBJECTS)
    count = f"{papers:,}" if isinstance(papers, int) else papers
    st.markdown(CSS + f'<div class="bl-bg{" calm" if calm else ""}" aria-hidden="true">{imgs}</div>'
                f'<p class="bl-note">Searches {count} open-access papers only. Not medical advice. '
                'Please don’t enter personal data.</p>', unsafe_allow_html=True)


def hero(papers: int | str) -> str | None:
    """Opening screen. Returns the example question that was clicked, if any."""
    count = f"{papers:,}" if isinstance(papers, int) else papers
    st.markdown('<div class="bl-hero"><h1>BioLit Assistant</h1>'
                f'<p>Ask about tissue engineering. Get an answer from {count} research papers, with every source shown.</p></div>',
                unsafe_allow_html=True)
    cols = [c for _ in range(0, len(EXAMPLES), 2) for c in st.columns(2, gap="small")]
    for i, q in enumerate(EXAMPLES):
        if cols[i].button(q, key=f"ex_{i}", use_container_width=True):
            return q
    return None


def scroll_to_question(n: int) -> None:
    """Bring the n-th question to the top of the window (our own fixed script, no user or model text in it)."""
    st.html(f"""<script>/* {int(n)} */ setTimeout(() => {{
        const q = [...document.querySelectorAll('[data-testid="stChatMessage"]')].filter(e => e.querySelector('.bl-user'))[{int(n)}];
        if (q) q.scrollIntoView({{block: "start", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth"}});
    }}, 120);</script>""", unsafe_allow_javascript=True)


def link_markers(text: str, urls: dict[int, str]) -> str:
    """[S1] -> a link to that paper. URLs come from our metadata, never from the model."""
    return re.sub(r"\[S(\d+)\]", lambda m: f"[\\[S{m[1]}\\]]({urls[int(m[1])]})" if int(m[1]) in urls else m[0], text)
