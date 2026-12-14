"""סוכן השוואת מחשבים ניידים - גרסה עם ה-SDK הרשמי של Anthropic."""
import truststore
truststore.inject_into_ssl()
import json
import os
import sys
import time

import anthropic

from prompts import SYSTEM_PROMPT
from tools import TOOL_DEFINITIONS, run_tool

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 1024
MAX_TURNS = 10


class AgentError(Exception):
    """שגיאה עם הודעה בעברית שמוצגת למשתמשת."""


def create_client():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("חסר מפתח API. הגדירי אותו ב-PowerShell:\n"
              '  $env:ANTHROPIC_API_KEY = "sk-ant-..."')
        sys.exit(1)
    # הבדל: ה-SDK קורא את המפתח מהסביבה בעצמו, ובונה את החיבור, הכותרות והגרסה בשבילנו.
    return anthropic.Anthropic()


def call_model(client, messages):
    # הבדל: ה-SDK שולח את הבקשה, מנסה שוב לבד במקרה של מגבלת קצב או תקלת רשת,
    # וזורק חריגות מוכנות לפי סוג השגיאה - אנחנו רק מתרגמות אותן להודעה בעברית.
    try:
        return client.messages.create(
            model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS, messages=messages,
        )
    except anthropic.AuthenticationError:
        raise AgentError("מפתח ה-API שגוי או לא תקף.")
    except anthropic.RateLimitError:
        raise AgentError("הגעת למגבלת הקצב. המתיני דקה ונסי שוב.")
    except anthropic.APIConnectionError:
        raise AgentError("שגיאת רשת. בדקי את החיבור לאינטרנט ונסי שוב.")
    except anthropic.APIStatusError as e:
        if "credit balance" in str(e).lower():
            raise AgentError("היתרה בחשבון לא מספיקה. יש להוסיף קרדיט בחשבון Anthropic.")
        raise AgentError(f"שגיאת API ({e.status_code}): {e.message}")


def get_tool_requests(response):
    # הבדל: ה-SDK מחזיר אובייקטים מוכנים, ניגשים לשדות עם נקודה (b.name).
    return [(b.id, b.name, b.input) for b in response.content if b.type == "tool_use"]


def get_text(response):
    # הבדל: גם כאן גישה עם נקודה לאובייקט מוכן (b.text).
    return "".join(b.text for b in response.content if b.type == "text")


def run_agent(client, messages):
    start = time.time()
    tool_calls = tokens_in = tokens_out = 0
    for turn in range(1, MAX_TURNS + 1):
        response = call_model(client, messages)
        tokens_in += response.usage.input_tokens
        tokens_out += response.usage.output_tokens
        messages.append({"role": "assistant", "content": response.content})

        tool_requests = get_tool_requests(response)
        if not tool_requests:  # המודל ענה בלי לבקש כלי (stop_reason != tool_use)
            print(f"\n{get_text(response)}\n")
            break

        results = []
        for tool_id, name, args in tool_requests:
            print(f"  [כלי] {name}({json.dumps(args, ensure_ascii=False)})")
            results.append({"type": "tool_result", "tool_use_id": tool_id,
                            "content": run_tool(name, args)})
            tool_calls += 1
        messages.append({"role": "user", "content": results})
    else:
        note = f"עצרתי אחרי {MAX_TURNS} סיבובים בלי תשובה סופית. נסי לנסח את הבקשה אחרת."
        print(f"\n{note}\n")
        messages.append({"role": "assistant", "content": note})

    print(f"[סטטיסטיקה] סיבובים: {turn} | קריאות לכלים: {tool_calls} | "
          f"טוקנים: קלט {tokens_in}, פלט {tokens_out} | זמן: {time.time() - start:.1f} שניות")


def main():
    client = create_client()
    print("סוכן השוואת מחשבים ניידים. כתבי מה את מחפשת (או 'יציאה' לסיום).")
    messages = []  # ההיסטוריה נשמרת בין שאלות
    while True:
        try:
            question = input("\nאת: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question == "יציאה":
            break
        if not question:
            continue
        size = len(messages)
        messages.append({"role": "user", "content": question})
        try:
            run_agent(client, messages)
        except AgentError as e:
            print(f"\nשגיאה: {e}\n")
            del messages[size:]  # מחזירים את ההיסטוריה למצב תקין
    print("להתראות!")


if __name__ == "__main__":
    main()