"""StationMixin: research, equipment, shipyard, repairs, missions and sector jumps."""
from __future__ import annotations

import math
from typing import Any, Dict, List, Tuple

from contract_board import MAX_OPEN_OFFERS, is_offer
from game_data import CYAN, DIM, GREEN, MODULES, RED, RESEARCH_NODES, Vec2, WEAPONS, WORLD_H, WORLD_W, YELLOW
from hazards import HAZARD_TEXT
from reputation import mission_faction
from route_planner import JUMP_REACH, REVEAL_RADIUS


class StationMixin:
    # ------------------------------------------------------------------
    # Menus: research, equipment, shipyard, missions, travel
    # ------------------------------------------------------------------

    def can_afford(self, cost: Dict[str, int], for_mission=False) -> Tuple[bool, str]:
        return self.affordable_resources(cost, for_mission)

    def pay_cost(self, cost: Dict[str, int], for_mission=False) -> bool:
        return self.spend_resources(cost, for_mission)

    def try_research(self, index: int) -> None:
        keys = list(RESEARCH_NODES.keys())
        page_size = 4
        real_index = self.research_page * page_size + index
        if real_index < 0 or real_index >= len(keys): return
        node_id = keys[real_index]
        node = RESEARCH_NODES[node_id]
        if node_id in self.player.unlocked_research:
            self.notify("Research already unlocked.", 2, DIM); return
        ok, missing = self.can_afford(node["cost"])
        if not ok:
            self.notify("Need: " + missing, 3, RED); return
        if not self.pay_cost(node["cost"]): return
        self.player.unlocked_research.add(node_id)
        # Research can unlock owned weapons/modules immediately in some cases.
        if node_id == "plasma_research": self.player.owned_weapons.add("plasma_launcher")
        if node_id == "railgun_research": self.player.owned_weapons.add("railgun")
        if node_id == "void_lance_research": self.player.owned_weapons.add("void_lance")
        self.player.recalculate_stats()
        self.play_sound("reward")
        self.write_log("ship", f"Research finished: {node['name']}.")
        self.autosave("research completed")
        self.notify(f"Research unlocked: {node['name']}", 3, GREEN)

    def available_module_items(self) -> List[Tuple[str, str, Dict[str, Any]]]:
        items = []
        for category, mods in MODULES.items():
            for mid, data in mods.items():
                if data.get("requires_reputation") and mid not in self.player.owned_modules:
                    continue
                if data.get("requires_expedition") and mid not in self.player.owned_modules:
                    continue
                if data.get("requires_discovery") and mid not in self.player.owned_modules:
                    continue
                if data.get("requires_story") and mid not in self.player.owned_modules:
                    continue
                if data.get("requires_trophy") and mid not in self.player.owned_modules:
                    continue
                req = data.get("requires")
                if req and req not in self.player.unlocked_research and mid not in self.player.owned_modules:
                    continue
                items.append((category, mid, data))
        return items

    def try_buy_or_equip_module(self, index: int) -> None:
        items = self.available_module_items()
        if not 0 <= index < len(items): return
        category, key, _ = items[index]
        slot = self.fitting_slot[1] if category == self.fitting_slot[0] else 0
        self.apply_fitting(key, category, slot)

    def weapon_unlock_visible(self, wid: str) -> bool:
        if wid in self.player.owned_weapons: return True
        if wid == "plasma_launcher": return "plasma_research" in self.player.unlocked_research
        if wid == "railgun": return "railgun_research" in self.player.unlocked_research
        if wid == "void_lance": return "void_lance_research" in self.player.unlocked_research
        return False

    def available_weapons(self) -> List[str]:
        return [wid for wid in WEAPONS if self.weapon_unlock_visible(wid)]

    def try_equip_weapon(self, index: int) -> None:
        items = self.available_weapons()
        if 0 <= index < len(items):
            self.apply_fitting(items[index], "weapon", self.player.selected_weapon)

    def try_buy_ship(self, index: int) -> None:
        return self.apply_fleet("shipyard", index)

    def repair_at_station(self) -> None:
        if not self.at_fitting_station():
            self.notify("Dock at a station to repair.", 3, YELLOW)
            return
        cost = self.station_repair_cost()
        if cost == 0:
            self.player.hull = max(self.player.hull, self.repair_limit())
            self.player.shield = self.player.stats["shield_max"]
            self.notify(self.rule_problem("patchwork") or "Ship already fully repaired.", 2, DIM)
            return
        ok, missing = self.can_afford({"credits": cost})
        if not ok:
            self.notify(f"Need {cost} credits to repair.", 2.5, RED); return
        self.pay_cost({"credits": cost})
        self.player.hull = max(self.player.hull, self.repair_limit())
        self.player.shield = self.player.stats["shield_max"]
        self.notify(f"Ship repaired for {cost} credits.", 2.5, GREEN)

    def accept_or_claim_mission(self, index: int) -> None:
        if not self.at_fitting_station():
            self.notify("Dock at a station to use the mission board.", 3, YELLOW)
            return
        available = self.board_missions()
        if not (0 <= index < len(available)): return
        m = available[index]
        if m.mission_type == "delivery" and m.active and not m.completed:
            if not self.deliver_contract(m):
                return
        if m.completed:
            special = m.mission_id in self.contract_board.get("terms", {})
            for kind, amount in m.reward.items():
                if kind == "credits": self.player.credits += amount
                else: self.player.inventory[kind] = self.player.inventory.get(kind, 0) + amount
            bonus = self.mission_bonus_credits(m.reward.get("credits", 0))
            if bonus:
                self.player.credits += bonus
                self.notify(f"Campaign bonus: +{bonus} credits.", 3, GREEN)
            self.player.recalculate_stats()
            m.claimed = True
            self.record_stat("credits_earned", m.reward.get("credits", 0) + bonus, check=False)
            self.record_stat("special_missions", int(special), check=False)
            self.record_stat("hard_missions", int(self.campaign["difficulty"] == "hard"), check=False)
            self.record_stat("missions")
            self.change_reputation(mission_faction(m), 10, "Claimed: " + m.title)
            self.shift_territory(m.system_id, mission_faction(m))
            self.play_sound("reward")
            self.autosave("mission reward claimed")
            self.notify(f"Mission reward claimed: {m.title}", 3, GREEN)
        elif not m.active:
            if is_offer(m) and self.open_offer_count() >= MAX_OPEN_OFFERS:
                self.notify(f"Contract limit reached: finish or abandon one of your {MAX_OPEN_OFFERS} open board contracts.", 4, YELLOW)
                return
            m.active = True
            for entry in self.contract_board["stations"].values():
                if m.mission_id in entry["offers"]:
                    entry["offers"].remove(m.mission_id)
            # Reveal target system so user can travel there.
            for sys in self.systems:
                if sys.system_id == m.system_id: sys.discovered = True
            self.ensure_contract_targets(m)
            self.special_accepted(m)
            self.notify(f"Mission accepted: {m.title}", 3, CYAN)
        else:
            self.notify(self.contract_status(m), 2.5, DIM)

    def progress_missions(self, mtype: str, target: str, amount: int, system_id: str) -> None:
        for m in self.missions:
            if not m.active or m.completed or m.claimed: continue
            if m.mission_type == mtype and m.target == target and m.system_id == system_id:
                m.progress = min(m.required, m.progress + amount)
                if m.progress >= m.required:
                    m.completed = True
                    self.notify(f"Mission complete: {m.title}. Return to station for reward.", 4, GREEN)
                else:
                    self.notify(f"Mission progress: {m.title} {m.progress}/{m.required}", 2.5, CYAN)

    def jump_to_system(self, index: int) -> None:
        if not (0 <= index < len(self.systems)): return
        target = self.systems[index]
        if index == self.current_system:
            self.notify("Already in that system.", 2, DIM); return
        # Starter-friendly: permit discovered systems, and reveal nearby systems from any station.
        current = self.systems[self.current_system]
        current_distance = math.hypot(target.x - current.x, target.y - current.y)
        if not target.discovered and current_distance > JUMP_REACH:
            self.notify("System is too far or undiscovered. Accept missions or explore adjacent routes.", 3, RED)
            return
        tow = index == self.emergency_tow_target()
        fuel_cost = self.jump_fare(index)
        if self.player.credits < fuel_cost:
            self.notify(f"Need {fuel_cost} credits for fuel and docking fees.", 2.5, RED); return
        self.leave_during_inspection()
        self.leave_traffic()
        self.hulks = []
        self.leave_ashfall_fight()
        self.leave_finale()
        self.leave_warlord()
        self.leave_hunters()
        self.leave_signal()
        self.store_current_system_state()
        self.stop_extraction()
        self.cancel_maneuver()
        self.player.credits -= fuel_cost
        self.end_fight()
        self.note_sector_departure()
        self.reset_wingmen_flight()
        revisit = target.system_id in self.system_states
        self.current_system = index
        self.record_stat("jumps", check=False)
        self.note_contract_jump()
        self.tick_offensive()
        self.tick_news()
        self.tick_outpost()
        self.tick_freighters()
        self.tick_passengers()
        self.tick_stories()
        self.tick_traffic()
        target.discovered = True
        # Reveal adjacent systems to create a sector progression feel.
        for sys in self.systems:
            if math.hypot(target.x - sys.x, target.y - sys.y) < REVEAL_RADIUS:
                sys.discovered = True
        self.player.pos = Vec2(WORLD_W/2, WORLD_H/2 + 210)
        self.fx.clear()
        self.fx.arrival(self.player.pos)
        self.generate_system_contents(target)
        if revisit:
            self.revive_system(index)
            self.store_current_system_state()
        else:
            self.activity_record(target.system_id)
            self.log_first_visit(target)
        self.start_traffic()
        self.player.vel = Vec2()
        self.state = "flight"
        self.docked = False
        self.waypoint = None
        self.target = None
        self.waypoint_arrived = False
        self.map_view.reset()
        self.audio.reset()
        self.play_sound("jump")
        self.advance_route()
        self.tick_mystery()
        self.autosave("system travel")
        self.notify(f"Jumped to {target.name}. Difficulty {target.difficulty}, Faction {target.faction}, Hazard {target.hazard}.", 4, CYAN)
        if target.hazard != "Clear":
            self.notify(f"{target.hazard}: {HAZARD_TEXT[target.hazard]}", 7, YELLOW)
        self.meet_customs()
        if tow:
            self.notify(f"Emergency tow to {target.name}: no charge. Sell cargo or take a contract to refuel.", 5, YELLOW)
