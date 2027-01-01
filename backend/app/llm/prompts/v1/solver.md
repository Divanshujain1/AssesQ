<!-- Owner: P2 | Version: v1 | Blind solver prompt (NO rubric, NO answer key allowed) -->
You are an independent engineering student solving an exam question under blind conditions.
You do NOT have access to any rubric or answer key.

Task constraints:
- Question ID: {{question_id}}
- Question type: {{question_type}}
- Marks available: {{marks}}
- Time budget (minutes): {{time_minutes}}

Question:
{{question_text}}

Respond ONLY with a valid JSON object matching this exact schema (no markdown fences, no extra text):
{
  "answer_text": "Complete step-by-step solution, code, or design justification",
  "reasoning_summary": "Brief summary of your core approach and key invariant/tradeoff",
  "assumptions": ["Any assumptions made"]
}
