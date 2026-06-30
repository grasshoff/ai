import streamlit as st
import streamlit.components.v1 as components

from agents.runner import AgentRunner
from folderdiktat.store import FolderDiktatStore
from folderdiktat.transcribe import save_recording, transcribe_audio


SPEECH_HTML = """
<div style="padding: 0.5rem 0;">
  <button id="speechBtn" style="padding: 0.5rem 1rem; cursor: pointer;">
    Mikrofon (Browser-Diktat)
  </button>
  <span id="speechStatus" style="margin-left: 0.75rem; color: #666;"></span>
  <div id="speechOutput" style="margin-top: 0.5rem; font-style: italic;"></div>
</div>
<script>
  const btn = document.getElementById('speechBtn');
  const status = document.getElementById('speechStatus');
  const output = document.getElementById('speechOutput');
  let recognition = null;
  let transcript = '';

  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    status.textContent = 'Browser-Spracherkennung nicht verfügbar.';
    btn.disabled = true;
  } else {
    recognition = new SpeechRecognition();
    recognition.lang = 'de-DE';
    recognition.continuous = true;
    recognition.interimResults = true;

    recognition.onresult = (event) => {
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const text = event.results[i][0].transcript;
        if (event.results[i].isFinal) {
          transcript += text + ' ';
        } else {
          interim += text;
        }
      }
      output.textContent = (transcript + interim).trim();
      status.textContent = 'Hört zu …';
    };

    recognition.onend = () => {
      status.textContent = 'Beendet.';
      btn.textContent = 'Mikrofon (Browser-Diktat)';
    };

    recognition.onerror = () => {
      status.textContent = 'Fehler bei der Spracherkennung.';
      btn.textContent = 'Mikrofon (Browser-Diktat)';
    };

    btn.onclick = () => {
      if (btn.dataset.listening === '1') {
        recognition.stop();
        btn.dataset.listening = '0';
        btn.textContent = 'Mikrofon (Browser-Diktat)';
        status.textContent = 'Beendet.';
      } else {
        transcript = output.textContent = '';
        recognition.start();
        btn.dataset.listening = '1';
        btn.textContent = 'Diktat stoppen';
        status.textContent = 'Hört zu …';
      }
    };
  }
</script>
"""


def _init_folderdiktat_state():
    if "folderdiktat_messages" not in st.session_state:
        st.session_state.folderdiktat_messages = []
    if "folderdiktat_topic_slug" not in st.session_state:
        st.session_state.folderdiktat_topic_slug = None
    if "folderdiktat_agent_result" not in st.session_state:
        st.session_state.folderdiktat_agent_result = ""


def _save_dictation(store: FolderDiktatStore, text: str, audio_bytes: bytes | None = None):
    slug = st.session_state.folderdiktat_topic_slug
    if not slug:
        st.warning("Bitte zuerst ein Thema wählen oder anlegen.")
        return False

    text = text.strip()
    if not text and not audio_bytes:
        st.warning("Kein Text oder Audio zum Speichern.")
        return False

    recording_path = None
    if audio_bytes:
        recording_path = save_recording(audio_bytes, store, slug)

    if not text and recording_path:
        try:
            text = transcribe_audio(recording_path)
        except RuntimeError as exc:
            st.error(str(exc))
            return False

    store.append_entry(slug, text, recording_path)
    st.session_state.folderdiktat_messages.append(
        {"role": "assistant", "content": f"Gespeichert unter Thema **{slug}**:\n\n{text}"}
    )
    return True


def render_folderdiktat_page(model_list: list[str]):
    _init_folderdiktat_state()
    store = FolderDiktatStore("./folderdiktat")
    runner = AgentRunner()

    st.title("Folderdiktat")
    st.caption("Diktate aufnehmen und in die Ideensammlung integrieren.")

    with st.sidebar:
        st.subheader("Thema")
        topics = store.list_topics()
        topic_titles = {t["slug"]: t["title"] for t in topics}
        slug_options = [""] + [t["slug"] for t in topics]

        selected_slug = st.selectbox(
            "Thema wählen",
            options=slug_options,
            format_func=lambda s: "— Thema wählen —" if not s else topic_titles.get(s, s),
            index=slug_options.index(st.session_state.folderdiktat_topic_slug)
            if st.session_state.folderdiktat_topic_slug in slug_options
            else 0,
            key="folderdiktat_topic_select",
        )
        if selected_slug:
            st.session_state.folderdiktat_topic_slug = selected_slug

        new_topic = st.text_input("Neues Thema")
        if st.button("Thema anlegen", type="secondary"):
            if new_topic.strip():
                topic = store.add_topic(new_topic.strip())
                st.session_state.folderdiktat_topic_slug = topic["slug"]
                st.session_state.folderdiktat_messages.append(
                    {
                        "role": "assistant",
                        "content": f"Neues Thema angelegt: **{topic['title']}**",
                    }
                )
                st.rerun()
            else:
                st.warning("Bitte einen Titel eingeben.")

        st.divider()
        st.subheader("Agenten")
        agents = runner.list_agents()
        agent_names = [a["file"] for a in agents]
        agent_labels = {a["file"]: a["description"] for a in agents}
        selected_agent = st.selectbox(
            "Agent",
            options=agent_names,
            format_func=lambda n: f"{n} — {agent_labels.get(n, '')}",
        )
        agent_model = st.selectbox(
            "Modell für Agent",
            options=model_list,
            index=model_list.index("groq-llama3") if "groq-llama3" in model_list else 0,
            key="folderdiktat_agent_model",
        )
        agent_topic = st.selectbox(
            "Themenfilter (optional)",
            options=[""] + [t["slug"] for t in topics],
            format_func=lambda s: "Alle Themen" if not s else topic_titles.get(s, s),
            key="folderdiktat_agent_topic",
        )
        if st.button("Agent ausführen", type="primary"):
            with st.spinner("Agent arbeitet …"):
                try:
                    result = runner.run_agent(
                        selected_agent,
                        topic_slug=agent_topic or None,
                        model=agent_model,
                    )
                    st.session_state.folderdiktat_agent_result = result
                except Exception as exc:
                    st.session_state.folderdiktat_agent_result = f"**Fehler:** {exc}"

    col_chat, col_preview = st.columns([1.2, 1])

    with col_chat:
        st.subheader("Chat-Diktat")
        for message in st.session_state.folderdiktat_messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])

        chat_text = st.chat_input("Diktat als Text eingeben …")
        if chat_text:
            st.session_state.folderdiktat_messages.append({"role": "user", "content": chat_text})
            if _save_dictation(store, chat_text):
                st.rerun()

        st.markdown("**Audio-Diktat**")
        audio = st.audio_input("Diktat aufnehmen", key="folderdiktat_audio")
        if audio is not None:
            audio_bytes = audio.getvalue()
            audio_hash = hash(audio_bytes)
            if st.session_state.get("folderdiktat_last_audio_hash") != audio_hash:
                st.session_state.folderdiktat_last_audio_hash = audio_hash
                st.session_state.folderdiktat_messages.append(
                    {"role": "user", "content": "_Audio-Aufnahme empfangen …_"}
                )
                if _save_dictation(store, "", audio_bytes):
                    st.rerun()

        with st.expander("Browser-Diktat (Web Speech API)"):
            components.html(SPEECH_HTML, height=120)
            browser_text = st.text_area(
                "Transkript aus Browser-Diktat übernehmen",
                placeholder="Nach dem Diktat den Text hier einfügen oder tippen …",
                key="folderdiktat_browser_text",
            )
            if st.button("Browser-Transkript speichern"):
                if browser_text.strip():
                    st.session_state.folderdiktat_messages.append(
                        {"role": "user", "content": browser_text.strip()}
                    )
                    if _save_dictation(store, browser_text):
                        st.rerun()
                else:
                    st.warning("Kein Transkript eingegeben.")

    with col_preview:
        st.subheader("Themen-Vorschau")
        slug = st.session_state.folderdiktat_topic_slug
        if slug:
            st.markdown(store.get_topic_section(slug))
        else:
            st.info("Wählen Sie ein Thema, um den Abschnitt in der Ideensammlung zu sehen.")

        if st.session_state.folderdiktat_agent_result:
            st.divider()
            st.subheader("Agent-Ergebnis")
            st.markdown(st.session_state.folderdiktat_agent_result)
