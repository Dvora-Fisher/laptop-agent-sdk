"""ממשק Streamlit לסוכן השוואת המחשבים הניידים, עם מתג בין SDK ל-API ישיר."""
import truststore
truststore.inject_into_ssl()
import json
import os
import time

import streamlit as st

import agent_raw
import agent_sdk
from tools import run_tool

st.set_page_config(page_title="השוואת מחשבים ניידים", page_icon="💻")
# כיווניות מימין לשמאל לכל הממשק, כולל טבלאות
st.markdown(
    "<style>.stApp, .stChatMessage, [data-testid='stChatInput'], table "
    "{direction: rtl; text-align: right;}</style>",
    unsafe_allow_html=True,
)
st.title("💻 סוכן השוואת מחשבים ניידים")

if not os.environ.get("ANTHROPIC_API_KEY"):
    st.error('חסר מפתח API. הגדירי ב-PowerShell: $env:ANTHROPIC_API_KEY = "sk-ant-..." והריצי שוב.')
    st.stop()

# --- בחירת הגרסה ---
mode = st.sidebar.radio("גרסת הסוכן", ["SDK", "API ישיר (requests)"])
agent = agent_sdk if mode == "SDK" else agent_raw

# החלפת גרסה מאפסת את השיחה: ההיסטוריה של SDK (אובייקטים) לא תואמת ל-API ישיר (מילונים)
if st.session_state.get("mode") != mode:
    st.session_state.mode = mode
    st.session_state.messages = []  # ההיסטוריה שנשלחת למודל
    st.session_state.chat = []      # מה שמוצג במסך

if st.sidebar.button("שיחה חדשה"):
    st.session_state.messages = []
    st.session_state.chat = []
    st.rerun()
st.sidebar.caption("החלפת גרסה מתחילה שיחה חדשה.")


@st.cache_resource
def get_client(mode_name):
    return agent.create_client()


client = get_client(mode)


def get_content_and_usage(response):
    # ב-SDK התשובה היא אובייקט (נקודה), ב-API ישיר היא מילון (סוגריים מרובעים)
    if isinstance(response, dict):
        return response["content"], response["usage"]["input_tokens"], response["usage"]["output_tokens"]
    return response.content, response.usage.input_tokens, response.usage.output_tokens


# הצגת השיחה עד כה
for m in st.session_state.chat:
    with st.chat_message(m["role"]):
        st.markdown(m["text"])
        if m.get("tools"):
            with st.expander(f"קריאות לכלים ({len(m['tools'])})"):
                for t in m["tools"]:
                    st.code(t, language=None)
        if m.get("stats"):
            st.caption(m["stats"])

question = st.chat_input("מה את מחפשת? למשל: מחשב ללימודים עד 4,000 ש״ח עם סוללה טובה")
if question:
    st.session_state.chat.append({"role": "user", "text": question})
    with st.chat_message("user"):
        st.markdown(question)

    messages = st.session_state.messages
    size = len(messages)
    messages.append({"role": "user", "content": question})

    with st.chat_message("assistant"):
        status = st.status("חושב...", expanded=True)
        tools_log, text, error = [], None, None
        start = time.time()
        tool_calls = tokens_in = tokens_out = 0
        try:
            for turn in range(1, agent.MAX_TURNS + 1):
                response = agent.call_model(client, messages)
                content, t_in, t_out = get_content_and_usage(response)
                tokens_in += t_in
                tokens_out += t_out
                messages.append({"role": "assistant", "content": content})

                tool_requests = agent.get_tool_requests(response)
                if not tool_requests:
                    text = agent.get_text(response)
                    break

                results = []
                for tool_id, name, args in tool_requests:
                    line = f"{name}({json.dumps(args, ensure_ascii=False)})"
                    status.code(line, language=None)
                    tools_log.append(line)
                    results.append({"type": "tool_result", "tool_use_id": tool_id,
                                    "content": run_tool(name, args)})
                    tool_calls += 1
                messages.append({"role": "user", "content": results})
            else:
                text = f"עצרתי אחרי {agent.MAX_TURNS} סיבובים בלי תשובה סופית. נסי לנסח את הבקשה אחרת."
                messages.append({"role": "assistant", "content": text})
        except agent.AgentError as e:
            del messages[size:]  # מחזירים את ההיסטוריה למצב תקין
            error = f"שגיאה: {e}"

        if error:
            status.update(label="אירעה שגיאה", state="error", expanded=False)
            st.error(error)
            st.session_state.chat.append({"role": "assistant", "text": error})
        else:
            status.update(label=f"סיימתי ({tool_calls} קריאות לכלים)", state="complete", expanded=False)
            stats = (f"{mode} | סיבובים: {turn} | קריאות לכלים: {tool_calls} | "
                     f"טוקנים: קלט {tokens_in}, פלט {tokens_out} | זמן: {time.time() - start:.1f} שניות")
            st.markdown(text)
            st.caption(stats)
            st.session_state.chat.append(
                {"role": "assistant", "text": text, "tools": tools_log, "stats": stats})