"""Apify Actor entry point for Korea Tools.

Runs one task per Actor run: Korean grant/contest deadlines, benefit matching,
net salary (single or batch), income tax, or car tax. Results are written to
the default dataset, one row per result. This Actor is free to use, and input values are never written to the run log.
"""

from __future__ import annotations

import asyncio
import os

from apify import Actor, Event

from .core import InputError, build_plan, normalize_result
from .korea_tools_client import DEFAULT_ENDPOINT, KoreaToolsClient, KoreaToolsError


async def main() -> None:
    async with Actor:
        input_data = await Actor.get_input() or {}
        try:
            plan = build_plan(input_data)
        except InputError as exc:
            Actor.log.error(f"Invalid input: {exc}")
            raise

        endpoint = os.environ.get("KOREA_TOOLS_ENDPOINT") or DEFAULT_ENDPOINT
        client = KoreaToolsClient(endpoint=endpoint)
        Actor.log.info(f"Korea Tools Actor: {len(plan)} tool call(s) to {endpoint}")

        saved_rows = 0

        async def on_aborting(_event_data=None) -> None:
            Actor.log.warning(f"Run is aborting; {saved_rows} row(s) already saved to the dataset.")
            await Actor.exit()

        Actor.on(Event.ABORTING, on_aborting)

        stop = False
        for index, unit in enumerate(plan, start=1):
            tool = unit["tool"]
            arguments = unit.get("arguments") or {}
            Actor.log.info(f"[{index}/{len(plan)}] {tool}")  # Never log input values (salary, label, profile); use a pseudonym for labels.
            try:
                result = await asyncio.to_thread(client.call_tool, tool, arguments)
            except KoreaToolsError as exc:
                Actor.log.error(f"{tool} failed: {exc}")
                raise

            rows = normalize_result(tool, result, unit.get("context"))
            if not rows:
                Actor.log.info(f"[{index}/{len(plan)}] {tool}: 0 rows returned")
            for row in rows:
                charge = await Actor.push_data(row)
                saved_rows += 1
                if getattr(charge, "event_charge_limit_reached", False):
                    Actor.log.warning("The user's max cost per run was reached; finishing early.")
                    stop = True
                    break
            if stop:
                break

        Actor.log.info(f"Done: {saved_rows} row(s) saved to the default dataset.")
