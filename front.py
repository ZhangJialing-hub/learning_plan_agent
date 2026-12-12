import json

import gradio as gr

import agent
from config import PLAN_FILE
from memory import list_history, load_profile

def load_current_plan():
    try:
        with open(PLAN_FILE, "r", encoding="utf-8") as f:
            plan = json.load(f)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None

    if not isinstance(plan, dict) or not isinstance(plan.get("plan"), list):
        return None

    return plan


def render_plan():
    plan = load_current_plan()

    if plan is None:
        return "### 当前计划\n\n还没有保存过计划，让 Agent 先生成一份吧。"

    lines = ["### 当前计划", "", f"**目标**：{plan.get('goal', '（未命名）')}", ""]

    total_hours = 0.0
    for item in plan["plan"]:
        if not isinstance(item, dict):
            continue

        hours = item.get("hours", 0)
        if isinstance(hours, (int, float)) and not isinstance(hours, bool):
            total_hours += hours

        lines.append(
            f"- **{item.get('day', '')}**（{hours} 小时）：{item.get('task', '')}"
        )

    lines.append("")
    lines.append(f"共 {len(plan['plan'])} 天，合计 {total_hours:g} 小时。")

    return "\n".join(lines)


def render_preferences():
    preferences = load_profile()["preferences"]

    if not preferences:
        return "### 已记住的偏好\n\n还没有记住任何偏好。"

    lines = ["### 已记住的偏好", ""]
    for key, value in preferences.items():
        lines.append(f"- **{key}**：{value}")

    return "\n".join(lines)


def render_history():
    items = list_history()

    if not items:
        return "### 历史计划\n\n还没有历史记录。"

    lines = ["### 历史计划", ""]
    for item in items:
        lines.append(
            f"- {item['goal']}（{item['days']} 天 · 每天最多 {item['max_hours']} 小时）"
        )

    return "\n".join(lines)



def chat(message, history):
    message = (message or "").strip()

    # 空白输入直接忽略，但侧栏仍然刷新一次
    if not message:
        return history, "", render_plan(), render_preferences(), render_history()

    # agent.ask_agent 需要 [{"role": "user"/"assistant", "content": "..."}]
    conversation = [
        {"role": item["role"], "content": item["content"]}
        for item in history
        if item.get("role") in ("user", "assistant")
        and isinstance(item.get("content"), str)
    ]

    try:
        reply = agent.ask_agent(message, conversation)
    except Exception as e:
        # 模型接口异常（例如 key 失效）不应该让整个页面崩掉
        reply = f"运行出错：{e}"

    history = history + [
        {"role": "user", "content": message},
        {"role": "assistant", "content": reply},
    ]

    # 一次对话可能改了计划、偏好或历史，所以侧栏一起刷新
    return history, "", render_plan(), render_preferences(), render_history()



with gr.Blocks(title="学习计划 Agent") as demo:

    gr.Markdown(
        "# 学习计划 Agent\n"
        "说出学习目标、天数和每天最多几小时，Agent 会调用工具生成计划并保存；"
        "也可以查看当前计划、历史记录，或让它记住你的长期偏好。"
    )

    with gr.Row():
        with gr.Column(scale=3, min_width=420):
            chatbot = gr.Chatbot(
                height=520,
                show_label=False,
                placeholder="还没有对话，输入你的学习目标开始吧。",
            )

            textbox = gr.Textbox(
                show_label=False,
                placeholder="例如：帮我制定一个 3 天的 Python 速成计划，每天最多 2 小时",
                autofocus=True,
            )

            with gr.Row():
                send_btn = gr.Button("发送", variant="primary")
                clear_btn = gr.Button("清空对话")

            gr.Examples(
                examples=[
                    "帮我制定一个 3 天的 Python 速成计划，每天最多 2 小时",
                    "以后我每天最多学 2 小时",
                    "看看我现在的计划",
                    "我以前制定过哪些计划",
                ],
                inputs=textbox,
                label="示例",
            )

        with gr.Column(scale=2, min_width=320):
            plan_box = gr.Markdown(render_plan())
            preference_box = gr.Markdown(render_preferences())
            history_box = gr.Markdown(render_history())
            refresh_btn = gr.Button("刷新侧栏", size="sm")

    outputs = [chatbot, textbox, plan_box, preference_box, history_box]

    textbox.submit(chat, [textbox, chatbot], outputs)
    send_btn.click(chat, [textbox, chatbot], outputs)

    refresh_btn.click(
        lambda: (render_plan(), render_preferences(), render_history()),
        None,
        [plan_box, preference_box, history_box],
    )

    clear_btn.click(lambda: [], None, chatbot, queue=False)


if __name__ == "__main__":
    demo.launch(theme=gr.themes.Soft())
