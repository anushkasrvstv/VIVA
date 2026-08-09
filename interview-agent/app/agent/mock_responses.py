"""
Canned responses for MOCK_LLM=1 demo mode.

When MOCK_LLM=1 the orchestrator replays this fixed scripted interview for
candidate cand_0042 (Priya Nair) instead of calling OpenAI, so the whole flow
can be demoed without an API key.

The sequence walks 5 distinct days (3, 13, 27, 19, 9) in exactly 8 questions:
day pairs get a follow-up, and the last two single questions close out the
interview so it completes on answer 8 with a report.
"""

QUESTIONS = [
    {
        "questionId": "q_001",
        "text": (
            "On Day 3 you ran 20 test inputs and ended with zero parse failures. "
            "What was the failure mode you had to fix to get from your first pass "
            "to a clean run, and how did the JSON schema make your chain-of-thought "
            "output more reliable?"
        ),
        "topic": "Chain-of-Thought & Structured Reasoning",
        "day": 3,
        "isFollowUp": False,
        "difficulty": "recall",
    },
    {
        "questionId": "q_002",
        "text": (
            "You kept all 20 inputs parsing cleanly at the end. When you hardened "
            "structured output with stop sequences, what was the tradeoff between a "
            "strict cutoff and a loose one, and how did you pick where to cut off "
            "without truncating useful reasoning?"
        ),
        "topic": "Chain-of-Thought & Structured Reasoning",
        "day": 3,
        "isFollowUp": True,
        "difficulty": "applied",
    },
    {
        "questionId": "q_003",
        "text": (
            "On Day 13 you flagged faithfulness as the worst metric in your RAG "
            "evaluation. Walk me through the tradeoff between faithfulness and recall "
            "in RAG evaluation - why does pushing one up often push the other down, "
            "and how would you balance them?"
        ),
        "topic": "RAG Evaluation & Faithfulness",
        "day": 13,
        "isFollowUp": False,
        "difficulty": "applied",
    },
    {
        "questionId": "q_004",
        "text": (
            "You said faithfulness was the weak spot in your pipeline. If a fluent "
            "but wrong citation slipped through to production, how would you detect "
            "it, quantify its blast radius, and remediate it end to end?"
        ),
        "topic": "RAG Evaluation & Faithfulness",
        "day": 13,
        "isFollowUp": True,
        "difficulty": "systems-thinking",
    },
    {
        "questionId": "q_005",
        "text": (
            "Day 27 you hit 12% cost savings against a 30% target. What are the main "
            "cost drivers in LLM API calls, and why did your caching strategy only "
            "close part of the gap?"
        ),
        "topic": "Cost Optimization",
        "day": 27,
        "isFollowUp": False,
        "difficulty": "recall",
    },
    {
        "questionId": "q_006",
        "text": (
            "If you had one shot to close the gap from 12% to 30%, what would you "
            "instrument and measure first so you could prove quality stayed neutral "
            "while spend dropped?"
        ),
        "topic": "Cost Optimization",
        "day": 27,
        "isFollowUp": True,
        "difficulty": "applied",
    },
    {
        "questionId": "q_007",
        "text": (
            "Day 19 wasn't in your run. How would you approach persisting agent "
            "state so a long-running agent can resume cleanly after an interruption?"
        ),
        "topic": "Agent Memory & State Management",
        "day": 19,
        "isFollowUp": False,
        "difficulty": "recall",
    },
    {
        "questionId": "q_008",
        "text": (
            "Day 9 wasn't in your run either. When would you choose hybrid search "
            "over pure vector search, and what would make the extra retrieval "
            "complexity worth it?"
        ),
        "topic": "Metadata Filtering & Hybrid Search",
        "day": 9,
        "isFollowUp": False,
        "difficulty": "recall",
    },
]

# One canned evaluation per answer (index i applies to answer i+1).
# shouldFollowUp drives the follow-up flow: day pairs continue on the same day,
# and the final answer closes the interview so it completes at exactly 8.
EVALUATIONS = [
    {
        "answerQuality": "strong",
        "shouldFollowUp": True,
        "nextDifficulty": "applied",
        "briefReason": "Accurately recalled the Day 3 failure mode and tied the JSON schema to reliable structured output.",
        "evidenceQuote": "Zero parse failures across all 20 test inputs after fixing the schema edge case.",
    },
    {
        "answerQuality": "neutral",
        "shouldFollowUp": False,
        "nextDifficulty": "applied",
        "briefReason": "Reasonable tradeoff framing, but the cutoff decision rule was described at a surface level.",
        "evidenceQuote": "Described strictness vs. truncation tradeoff for stop sequences.",
    },
    {
        "answerQuality": "strong",
        "shouldFollowUp": True,
        "nextDifficulty": "systems-thinking",
        "briefReason": "Clearly articulated the faithfulness/recall tension and a credible balancing strategy.",
        "evidenceQuote": "Correctly identified faithfulness as the pipeline's worst-performing metric.",
    },
    {
        "answerQuality": "weak",
        "shouldFollowUp": False,
        "nextDifficulty": "recall",
        "briefReason": "Detection and remediation steps were named but lacked concrete measurement thresholds.",
        "evidenceQuote": "Proposed detection and remediation but without a concrete scoring cut-off.",
    },
    {
        "answerQuality": "neutral",
        "shouldFollowUp": True,
        "nextDifficulty": "applied",
        "briefReason": "Named the right cost drivers, but the caching explanation did not fully justify the 12% vs 30% gap.",
        "evidenceQuote": "Identified token count and cache hits as the main cost levers.",
    },
    {
        "answerQuality": "strong",
        "shouldFollowUp": False,
        "nextDifficulty": "applied",
        "briefReason": "Concrete instrumentation plan that ties spend reduction to a neutral-quality guardrail.",
        "evidenceQuote": "Would track cache hit rate and answer-quality evals side by side.",
    },
    {
        "answerQuality": "neutral",
        "shouldFollowUp": False,
        "nextDifficulty": "recall",
        "briefReason": "Conceptual checkpointing answer; solid direction but missing failure recovery specifics.",
        "evidenceQuote": "Approached persistence and resume conceptually.",
    },
    {
        "answerQuality": "weak",
        "shouldFollowUp": False,
        "nextDifficulty": "recall",
        "briefReason": "High-level hybrid search rationale without concrete ranking or latency tradeoffs.",
        "evidenceQuote": "Reasoned about hybrid vs vector search at a high level.",
    },
]

REPORT = {
    "overallSummary": (
        "Priya demonstrated solid reasoning on structured output and RAG faithfulness, "
        "and gave a thoughtful but incomplete plan on cost optimization. She approached "
        "the skipped agent-memory and hybrid-search topics conceptually, showing good "
        "instincts that need hands-on reinforcement."
    ),
    "strengths": [
        {
            "topic": "Chain-of-Thought & Structured Reasoning",
            "day": 3,
            "evidence": "Zero parse failures across all 20 test inputs; clearly tied JSON schema to reliable output.",
        },
        {
            "topic": "RAG Evaluation & Faithfulness",
            "day": 13,
            "evidence": "Correctly identified faithfulness as the worst metric and articulated the faithfulness/recall tradeoff.",
        },
        {
            "topic": "Cost Optimization",
            "day": 27,
            "evidence": "Named the right cost drivers and proposed concrete instrumentation to close the 12% vs 30% gap.",
        },
    ],
    "growthAreas": [
        {
            "topic": "Agent Memory & State Management",
            "day": 19,
            "evidence": "Skipped in the run; reasoned about checkpointing conceptually.",
            "suggestedNextStep": "Build a checkpoint-based resume flow in LangGraph with a recovery test.",
        },
        {
            "topic": "Metadata Filtering & Hybrid Search",
            "day": 9,
            "evidence": "Skipped in the run; rationale for hybrid search stayed high level.",
            "suggestedNextStep": "Complete a hybrid search mission with BM25 + vector fusion and measure the latency cost.",
        },
    ],
    "coverageMap": [
        {
            "day": 3,
            "topicsCovered": ["Chain-of-Thought & Structured Reasoning"],
            "depthReached": "applied",
        },
        {
            "day": 13,
            "topicsCovered": ["RAG Evaluation & Faithfulness"],
            "depthReached": "systems-thinking",
        },
        {
            "day": 27,
            "topicsCovered": ["Cost Optimization"],
            "depthReached": "applied",
        },
        {
            "day": 19,
            "topicsCovered": ["Agent Memory & State Management"],
            "depthReached": "recall",
        },
        {
            "day": 9,
            "topicsCovered": ["Metadata Filtering & Hybrid Search"],
            "depthReached": "recall",
        },
    ],
    "communicationNotes": "Clear, direct answers; good instincts on tradeoffs, thinner on concrete measurements for the weaker areas.",
    "readinessSignal": "close",
}
