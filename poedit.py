import io
import hashlib
import tempfile
import datetime
from pathlib import Path

import polib
import streamlit as st
# Code was written with ChatGPT, releasing to the public domain as is under GPL$

# Persistente opslag in project
from pathlib import Path as _PathAlias  # local alias to avoid regex confusion
DATA_DIR = _PathAlias("data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

st.set_page_config(page_title="PO Editor", layout="wide")

# -----------------------------
# Helpers
# -----------------------------

def _hash_bytes(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()

@st.cache_data(show_spinner=False)
def load_po_from_bytes(data: bytes):
    """Parse a .po from raw bytes by writing to a temp file to satisfy polib.pofile()."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".po") as tmp:
        tmp.write(data)
        tmp.flush()
        temp_path = tmp.name
    return polib.pofile(temp_path)

@st.cache_data(show_spinner=False)
def render_export_bytes(po_text: str) -> bytes:
    return po_text.encode("utf-8")

# -----------------------------
# Sidebar: file handling
# -----------------------------

st.sidebar.title("Bestand")
uploaded = st.sidebar.file_uploader("Upload .po", type=["po"], accept_multiple_files=False)
existing_path = st.sidebar.text_input("Of open pad naar .po", value=str((DATA_DIR / "upload.po").resolve()), key="open_po_path")
if st.sidebar.button("Open pad"):
    fp = Path(existing_path)
    if fp.exists():
        st.session_state.po_bytes = fp.read_bytes()
        st.session_state.po_name = fp.name
        st.session_state.file_path = str(fp)
        st.session_state.po = polib.pofile(str(fp))
    else:
        st.sidebar.error("Bestand niet gevonden")

if "po_bytes" not in st.session_state:
    st.session_state.po_bytes = None
if "po_name" not in st.session_state:
    st.session_state.po_name = None
if "po" not in st.session_state:
    st.session_state.po = None

if uploaded is not None:
    data = uploaded.read()
    st.session_state.po_bytes = data
    st.session_state.po_name = uploaded.name
    file_path_uploaded = DATA_DIR / uploaded.name
    file_path_uploaded.write_bytes(data)
    st.session_state.file_path = str(file_path_uploaded)
    st.session_state.po = polib.pofile(str(file_path_uploaded))

# Initialize from prior session if present
po = st.session_state.po
po_name = st.session_state.po_name or "upload.po"
file_path = Path(st.session_state.get("file_path", DATA_DIR / po_name))

# -----------------------------
# UI guards
# -----------------------------

if po is None:
    st.info("Upload eerst een .po bestand in de sidebar.")
    st.stop()

# -----------------------------
# Top bar actions
# -----------------------------

left, mid, right = st.columns([4, 3, 3])
with left:
    st.write(f"Actief bestand: {po_name}")
with mid:
    if st.button("Opslaan naar schijf"):
        po.save(str(file_path))
        st.success(f"Opgeslagen: {file_path}")
    if st.button("Opslaan als .po (download)"):
        po_text = po.__unicode__()
        st.download_button(
            label="Download .po",
            data=render_export_bytes(po_text),
            file_name=po_name,
            mime="text/x-gettext-translation",
            key="download_po_btn",
        )
        
with right:
    if st.button("Compileer naar .mo (download)"):
        # Compile to .mo in memory
        mo_bytes_io = io.BytesIO()
        po.save_as_mofile(mo_bytes_io)
        st.download_button(
            label="Download .mo",
            data=mo_bytes_io.getvalue(),
            file_name=Path(po_name).with_suffix(".mo").name,
            mime="application/octet-stream",
            key="download_mo_btn",
        )

# -----------------------------
# Mode switch
# -----------------------------

mode = st.radio("Navigatie", ["Bewerken", "Admin"], horizontal=True)

# -----------------------------
# Filters + zoek
# -----------------------------

if mode == "Bewerken":
    autosave = st.checkbox("Autosave bij wijziging", value=True)
    if "po_changed" not in st.session_state:
        st.session_state.po_changed = False
    fcol1, fcol2, fcol3, fcol4 = st.columns([3, 3, 3, 3])
    with fcol1:
        show_untranslated = st.checkbox("Alleen onvertaald", value=False)
    with fcol2:
        show_fuzzy = st.checkbox("Alleen fuzzy", value=False)
    with fcol3:
        include_obsolete = st.checkbox("Inclusief obsolete", value=False)
    with fcol4:
        query = st.text_input("Zoek in msgid/msgstr", value="")

    # Build filtered index list once, using global indices for stable keys
    def entry_matches(e: polib.POEntry) -> bool:
        if not include_obsolete and e.obsolete:
            return False
        if show_untranslated and e.msgstr:
            return False
        if show_fuzzy and not e.fuzzy:
            return False
        if query:
            q = query.lower()
            if q not in (e.msgid or "").lower() and q not in (e.msgstr or "").lower():
                return False
        return True

    all_entries = list(po)
    filtered_indices = [i for i, e in enumerate(all_entries) if entry_matches(e)]
    total = len(filtered_indices)

    if total == 0:
        st.warning("Geen entries die voldoen aan de filters.")
    else:
        per_page = st.number_input("Per pagina", min_value=10, max_value=500, value=100, step=10)
        max_page = (total - 1) // per_page + 1
        page = st.number_input("Pagina", min_value=1, max_value=max_page, value=1)
        start = (page - 1) * per_page
        end = min(start + int(per_page), total)
        st.caption(f"Entries {start + 1} t/m {end} van {total}")

        # Editing loop
        for rank, global_idx in enumerate(filtered_indices[start:end], start=start + 1):
            e = all_entries[global_idx]
            c1, c2, c3 = st.columns([4, 5, 3])

            with c1:
                st.markdown(f"**Engels**")
                st.text_area(
                    label=f"msgid_{global_idx}",
                    value=e.msgid,
                    key=f"msgid_view_{global_idx}",
                    height=100,
                    disabled=True,
                )
                if e.msgid_plural:
                    st.markdown("Meervoud")
                    st.text_area(
                        label=f"msgid_plural_{global_idx}",
                        value=e.msgid_plural,
                        key=f"msgid_plural_view_{global_idx}",
                        height=70,
                        disabled=True,
                    )
                if e.tcomment:
                    st.caption(f"Translator comment: {e.tcomment}")
                if e.comment:
                    st.caption(f"Developer comment: {e.comment}")

            with c2:
                st.markdown("**Nederlandse vertaling**")
                if e.msgid_plural:
                    # plural forms stored in msgstr_plural dict
                    existing_plural = {k: v for k, v in e.msgstr_plural.items()}
                    nplurals = max(existing_plural.keys(), default=1) + 1
                    # Offer up to 4 plural forms; actual count depends on locale
                    for n in range(min(max(nplurals, 2), 4)):
                        key_pl = f"edit_plural_{global_idx}_{n}"
                        val = existing_plural.get(n, "")
                        new_val = st.text_input(f"n={n}", value=val, key=key_pl)
                        if new_val != val:
                            st.session_state.po_changed = True
                            e.msgstr_plural[n] = new_val
                else:
                    key_single = f"edit_single_{global_idx}"
                    new_val = st.text_area(
                        "",
                        value=e.msgstr or "",
                        key=key_single,
                        height=100,
                    )
                    if new_val != (e.msgstr or ""):
                        e.msgstr = new_val
                        st.session_state.po_changed = True

                opt1, opt2, opt3 = st.columns(3)
                with opt1:
                    fuzzy_now = st.checkbox("Fuzzy", value=e.fuzzy, key=f"fuzzy_{global_idx}")
                    e.flags = [f for f in e.flags if f != "fuzzy"] + (["fuzzy"] if fuzzy_now else [])
                    st.session_state.po_changed = True
                with opt2:
                    obsolete_now = st.checkbox("Obsolete", value=e.obsolete, key=f"obsolete_{global_idx}")
                    e.obsolete = obsolete_now
                    st.session_state.po_changed = True
                with opt3:
                    if st.button("Leeg vertaling", key=f"clear_{global_idx}"):
                        if e.msgid_plural:
                            e.msgstr_plural = {}
                        else:
                            e.msgstr = ""
                        st.session_state.po_changed = True

            with c3:
                if st.button("AI suggestie", key=f"ai_{global_idx}"):
                    suggestion = f"Voorstel: {e.msgid}"
                    if e.msgid_plural:
                        e.msgstr_plural[0] = suggestion
                    else:
                        e.msgstr = suggestion
                    st.session_state.po_changed = True
                if st.button("Bewaar regel", key=f"save_{global_idx}"):
                    st.session_state.po = po
                    po.save(str(file_path))
                    st.success("Regel opgeslagen")
                    backup_name = f"{Path(po_name).stem}_{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}.po"
                    st.download_button(
                        label="Download backup van deze wijziging",
                        data=render_export_bytes(po.__unicode__()),
                        file_name=backup_name,
                        mime="text/x-gettext-translation",
                        key=f"dl_backup_{global_idx}",
                    )(
                        label="Download backup van deze wijziging",
                        data=render_export_bytes(po.__unicode__()),
                        file_name=backup_name,
                        mime="text/x-gettext-translation",
                        key=f"dl_backup_{global_idx}",
                    )
                st.caption(f"Index {global_idx}")

# Globale autosave
if mode == "Bewerken" and st.session_state.get("po_changed"):
    if autosave:
        po.save(str(file_path))
        st.session_state.po_changed = False
        st.toast("Wijzigingen automatisch opgeslagen")
    else:
        if st.button("Nu opslaan"):
            po.save(str(file_path))
            st.session_state.po_changed = False
            st.success("Opgeslagen")

elif mode == "Admin":
    st.subheader("Header en metadata")
    hdr = po.metadata
    colA, colB, colC = st.columns(3)
    with colA:
        project = st.text_input("Project-Id-Version", value=hdr.get("Project-Id-Version", ""))
        lang = st.text_input("Language", value=hdr.get("Language", ""))
    with colB:
        team = st.text_input("Language-Team", value=hdr.get("Language-Team", ""))
        last_trans = st.text_input("Last-Translator", value=hdr.get("Last-Translator", ""))
    with colC:
        pot_date = st.text_input("POT-Creation-Date", value=hdr.get("POT-Creation-Date", ""))
        rev_date = st.text_input("PO-Revision-Date", value=hdr.get("PO-Revision-Date", ""))

    if st.button("Metadata opslaan"):
        po.metadata.update({
            "Project-Id-Version": project,
            "Language": lang,
            "Language-Team": team,
            "Last-Translator": last_trans,
            "POT-Creation-Date": pot_date,
            "PO-Revision-Date": rev_date or datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M+0000"),
        })
        st.success("Metadata bijgewerkt.")

    st.divider()
    st.subheader("Export")
    c1, c2 = st.columns(2)
    with c1:
        po_text = po.__unicode__()
        st.download_button(
            label="Download .po",
            data=render_export_bytes(po_text),
            file_name=po_name,
            mime="text/x-gettext-translation",
        )
    with c2:
        mo_bytes_io = io.BytesIO()
        po.save_as_mofile(mo_bytes_io)
        st.download_button(
            label="Download .mo",
            data=mo_bytes_io.getvalue(),
            file_name=Path(po_name).with_suffix(".mo").name,
            mime="application/octet-stream",
        )

    st.divider()
    st.subheader("Logboek")
    st.write("Nog te implementeren: schrijf wijzigingen weg naar een auditlog met timestamp en gebruiker.")
