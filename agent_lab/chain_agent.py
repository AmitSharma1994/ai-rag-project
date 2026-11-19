"""Standard model-tool loop using LangChain create_agent."""
import argparse
import json
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware
from agent_lab.shared import SYSTEM, make_model, make_tools, message_summary, validate_question

def build_agent(model=None, *, model_limit=4, tool_limit=3):
    return create_agent(model=model if model is not None else make_model(), tools=make_tools(),
                        system_prompt=SYSTEM,
                        middleware=[ModelCallLimitMiddleware(run_limit=model_limit, exit_behavior='error'),
                                    ToolCallLimitMiddleware(run_limit=tool_limit, exit_behavior='error')])

def run(question, model_name=None):
    validate_question(question)
    result = build_agent(make_model(model_name)).invoke(
        {'messages': [('user', question)]}, config={'recursion_limit': 16})
    return {'mode': 'ollama' if model_name else 'scripted demo (no LLM)',
            'messages': message_summary(result['messages'])}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('question')
    parser.add_argument('--model', help='Installed local Ollama model supporting tool calling')
    args = parser.parse_args()
    try:
        print(json.dumps(run(args.question, args.model), indent=2, ensure_ascii=False))
    except Exception as exc:
        parser.exit(1, f'{type(exc).__name__}: {exc}\n')

if __name__ == '__main__':
    main()
