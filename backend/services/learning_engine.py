"""Learning Engine: generates lessons from completed trades for AGY continuous improvement."""
from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING
from uuid import uuid4

from backend.models import utc_iso

if TYPE_CHECKING:
    from backend.database import Repository
    from backend.services.ai_reasoning_worker import AIReasoningWorker


class LearningEngine:
    """Reflects on trade outcomes and generates lessons for future AGY decisions."""

    def __init__(self, ai_worker: AIReasoningWorker, repo: Repository):
        self.ai_worker = ai_worker
        self.repo = repo

    async def generate_lesson_from_outcome(
        self,
        signal_id: str,
        signal_data: dict,
        outcome: str,
        hit_price: float,
        hit_level: str,
    ) -> None:
        """
        Generate a learning lesson from a completed trade (SL or TP hit).

        Uses AGY in reflection mode to analyze what went right or wrong.
        """
        symbol = str(signal_data.get("symbol", ""))
        setup_type = str(signal_data.get("setup_type", ""))
        direction = str(signal_data.get("direction", ""))
        entry_price = float(signal_data.get("entry_price", 0.0))
        stop_loss = float(signal_data.get("stop_loss", 0.0))

        # Build entry conditions snapshot
        try:
            payload = signal_data.get("payload_json", "{}")
            if isinstance(payload, str):
                import json
                payload = json.loads(payload)
        except Exception:
            payload = {}

        entry_conditions = {
            "symbol": symbol,
            "direction": direction,
            "setup_type": setup_type,
            "entry_price": entry_price,
            "stop_loss": stop_loss,
            "hit_price": hit_price,
            "hit_level": hit_level,
            "outcome": outcome,
            "h4_structure": payload.get("charts", {}).get("h4_structure", ""),
            "h1_structure": payload.get("charts", {}).get("h1_structure", ""),
            "m15_structure": payload.get("charts", {}).get("m15_structure", ""),
            "scout_score": payload.get("scout", {}).get("candidate_score", 0),
            "news_risk": payload.get("news", {}).get("event_risk", ""),
            "sentiment": payload.get("sentiment", {}).get("label", ""),
        }

        decision_rationale = str(signal_data.get("reasoning", ""))

        # Generate lesson using AGY in reflection mode
        lesson_learned = await self._reflect_with_agy(
            symbol, entry_conditions, decision_rationale, outcome
        )

        # Categorize and score the lesson
        lesson_category = self._categorize_lesson(outcome, entry_conditions, lesson_learned)
        importance_score = self._score_importance(outcome, entry_conditions)

        # Save to database
        lesson_id = str(uuid4())
        self.repo.save_trade_lesson(
            lesson_id=lesson_id,
            signal_id=signal_id,
            symbol=symbol,
            setup_type=setup_type,
            direction=direction,
            entry_conditions=entry_conditions,
            decision_rationale=decision_rationale,
            outcome=outcome,
            outcome_price=hit_price,
            outcome_timestamp=utc_iso(),
            lesson_learned=lesson_learned,
            lesson_category=lesson_category,
            importance_score=importance_score,
        )

        self.repo.add_system_event(
            "INFO",
            "LearningEngine",
            f"Generated lesson {lesson_id} from {symbol} {outcome}: {lesson_learned[:100]}",
            correlation_id=signal_data.get("correlation_id", ""),
        )

    async def _reflect_with_agy(
        self,
        symbol: str,
        entry_conditions: dict,
        decision_rationale: str,
        outcome: str,
    ) -> str:
        """Use AGY engine to reflect on what went wrong or right."""
        import json

        reflection_prompt = (
            f"You are reflecting on a completed {symbol} trade to learn from the outcome.\n\n"
            f"TRADE DETAILS:\n{json.dumps(entry_conditions, indent=2)}\n\n"
            f"ORIGINAL DECISION RATIONALE:\n{decision_rationale}\n\n"
            f"OUTCOME: {outcome}\n\n"
            "TASK: Analyze what went wrong (if SL hit) or what went right (if TP hit). "
            "Write a concise lesson (1-2 sentences) that will help avoid this mistake or repeat this success. "
            "Focus on structural/technical factors, not luck. "
            "Be specific about what to look for or avoid in future setups.\n\n"
            "OUTPUT: Return a JSON object with a single field 'lesson' containing your reflection."
        )

        # Try to invoke AGY for reflection (with timeout/fallback)
        try:
            # Build a minimal schema for reflection
            reflection_schema = {
                "type": "object",
                "properties": {
                    "lesson": {"type": "string"}
                },
                "required": ["lesson"]
            }

            # Save temp schema
            schema_file = self.ai_worker._sandbox_dir / "reflection_schema.json"
            schema_file.write_text(json.dumps(reflection_schema), encoding="utf-8")

            exe = self.ai_worker.resolve_executable()
            if not exe:
                return self._fallback_lesson(outcome, entry_conditions)

            import subprocess
            cmd = [
                exe,
                "-p",
                reflection_prompt,
                "--output-format",
                "json",
                "--json-schema",
                str(schema_file),
                "--disable-slash-commands",
                "--mode",
                "plan",
                "--model",
                self.ai_worker.settings.agy_model,
                "--print-timeout",
                "30s",
            ]

            proc = await asyncio.to_thread(
                subprocess.run,
                cmd,
                cwd=str(self.ai_worker._sandbox_dir),
                capture_output=True,
                text=True,
                timeout=35,
                encoding="utf-8",
                errors="replace",
            )

            if proc.returncode != 0:
                return self._fallback_lesson(outcome, entry_conditions)

            envelope = json.loads(proc.stdout)
            structured = envelope.get("structured_output", {})
            lesson = str(structured.get("lesson", "")).strip()

            if lesson:
                return lesson[:500]  # Cap at 500 chars
            else:
                return self._fallback_lesson(outcome, entry_conditions)

        except Exception as exc:
            self.repo.add_system_event(
                "WARNING",
                "LearningEngine",
                f"AGY reflection failed for {symbol}, using fallback: {exc}"
            )
            return self._fallback_lesson(outcome, entry_conditions)

    def _fallback_lesson(self, outcome: str, entry_conditions: dict) -> str:
        """Generate a basic lesson when AGY reflection fails."""
        if outcome.startswith("SL"):
            return (
                f"Stop loss hit on {entry_conditions.get('symbol')} {entry_conditions.get('direction')} "
                f"with {entry_conditions.get('h4_structure')}/{entry_conditions.get('h1_structure')} structure. "
                f"Review alignment and invalidation levels."
            )
        elif outcome.startswith("TP"):
            return (
                f"Target {outcome} reached on {entry_conditions.get('symbol')} {entry_conditions.get('direction')} "
                f"with {entry_conditions.get('setup_type')} setup. Strategy worked as expected."
            )
        else:
            return f"Trade outcome: {outcome}. Review trade thesis and execution."

    def _categorize_lesson(self, outcome: str, entry_conditions: dict, lesson: str) -> str:
        """Categorize the lesson by failure/success type."""
        lesson_lower = lesson.lower()

        if "structure" in lesson_lower or "bos" in lesson_lower or "choch" in lesson_lower:
            return "structure"
        elif "news" in lesson_lower or "event" in lesson_lower or "blackout" in lesson_lower:
            return "news_event"
        elif "stop" in lesson_lower or "invalidation" in lesson_lower:
            return "stop_placement"
        elif "target" in lesson_lower or "tp" in lesson_lower:
            return "target_selection"
        elif "entry" in lesson_lower or "zone" in lesson_lower:
            return "entry_timing"
        elif "volume" in lesson_lower or "poc" in lesson_lower or "vp" in lesson_lower:
            return "volume_profile"
        else:
            return "general"

    def _score_importance(self, outcome: str, entry_conditions: dict) -> float:
        """Score the lesson importance (higher = more important to remember)."""
        base_score = 1.0

        # SL hits are more important to learn from than TP hits
        if outcome.startswith("SL"):
            base_score = 2.0
        elif outcome == "TP3_HIT":
            base_score = 1.5  # Perfect execution worth remembering

        # High scout score failures are important
        scout_score = entry_conditions.get("scout_score", 0)
        if scout_score >= 70 and outcome.startswith("SL"):
            base_score += 0.5

        # News event outcomes are important
        news_risk = entry_conditions.get("news_risk", "")
        if news_risk in {"HIGH", "MEDIUM"} and outcome.startswith("SL"):
            base_score += 0.3

        return min(base_score, 3.0)  # Cap at 3.0
