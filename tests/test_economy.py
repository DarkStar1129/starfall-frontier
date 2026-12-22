"""Economy pass (v3.36): loot, contract pay, enemy aim, recovery fee, delivery goods and fuel safety."""
import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ['SDL_VIDEODRIVER'] = 'dummy'
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = '1'
import main
from campaign_mode import DIFFICULTIES, DIFFICULTY_ORDER
from combat import RECOVERY_FEE_BASE, RECOVERY_FEE_STEP
from contract_board import OFFER_PREFIX
from game_data import CONTRACT_PAY, LOOT_TABLES, Vec2, contract_pay
from route_planner import jump_cost
from ships import Enemy


class EconomyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.g = main.Game((960, 540), data_dir=Path(self.temp.name), start_menu=False)
        self.g.settings['autosave'] = False
        self.addCleanup(main.pygame.quit)
        self.state = random.getstate(); random.seed(11)
        self.addCleanup(random.setstate, self.state)

    def index(self, name):
        return next(i for i, s in enumerate(self.g.systems) if s.name == name)

    def place(self, name, credits):
        """Put the ship in a system (generating it) with the given credits."""
        g = self.g
        i = self.index(name)
        g.systems[i].discovered = True
        g.current_system = i
        g.generate_system_contents(g.systems[i])
        g.player.credits = credits
        g.docked = False
        return i

    # ------------------------------------------------------------------
    # A. Loot and contract pay
    # ------------------------------------------------------------------
    def bundles(self, threat, table='raider', count=3000):
        self.g.loot = []
        drops = []
        for _ in range(count):
            before = len(self.g.loot)
            self.g.spawn_loot_bundle(Vec2(), table, threat)
            drops.append(len(self.g.loot) - before)
        return drops, self.g.loot

    def test_drop_count_no_longer_grows_with_threat(self):
        for threat in (1, 5):
            drops, _ = self.bundles(threat, count=400)
            self.assertEqual((min(drops), max(drops)), (2, 4))

    def test_research_yield_per_kill_is_kept(self):
        # Before the pass a bundle had 3+threat drops of randint(1,4)+threat//2 research data.
        weight = dict(LOOT_TABLES['cult'])
        share = weight['research_data'] / sum(weight.values())
        for threat in (1, 5):
            _, loot = self.bundles(threat, 'cult', 4000)
            mean = sum(i.amount for i in loot if i.kind == 'research_data') / 4000
            before = (3 + threat) * share * (2.5 + threat // 2)
            self.assertAlmostEqual(mean / before, 1, delta=.12)

    def test_sellable_loot_is_trimmed(self):
        _, loot = self.bundles(5, count=2000)
        parts = [i.amount for i in loot if i.kind.endswith('_parts')]
        credits = [i.amount for i in loot if i.kind == 'credits']
        self.assertLessEqual(max(parts), 5 + 5 // 2)
        self.assertLessEqual(max(credits), 20 * 5)

    def test_contracts_pay_more(self):
        self.assertEqual(CONTRACT_PAY, 1.5)
        self.assertEqual(contract_pay(200), 300)
        g = self.g
        g.docked = True; g.player.pos = Vec2(g.station_pos)
        g.refresh_contract_board(force=True)
        station = g.systems[g.current_system]
        bounties = [m for m in g.missions if m.mission_id.startswith(OFFER_PREFIX) and m.mission_type == 'kill'
                    and m.mission_id not in g.contract_board['terms']]
        self.assertTrue(bounties)
        for m in bounties:
            target = next(s for s in g.systems if s.system_id == m.system_id)
            self.assertEqual(m.reward['credits'], contract_pay(55 * m.required + 50 * target.difficulty)
                             + g.travel_bonus(station, target))
        sector = next(m for m in g.missions if m.mission_id == 'kill_sys_0')
        self.assertEqual(sector.reward['credits'], contract_pay(140 + 95))

    # ------------------------------------------------------------------
    # B. Enemies lead their shots by difficulty
    # ------------------------------------------------------------------
    def test_difficulty_lead_values(self):
        leads = [DIFFICULTIES[k]['lead'] for k in DIFFICULTY_ORDER]
        self.assertEqual(leads, [0.0, 0.5, 1.0])

    def test_leading_shot_meets_a_moving_target(self):
        enemy = Enemy('raider_gunship', Vec2(1000, 1000), 1)
        target = self.g.player
        target.pos = Vec2(1000, 1500); target.vel = Vec2(200, 0)
        offset = target.pos - enemy.pos
        straight = enemy.aim_direction(target, offset, 0.0)
        self.assertAlmostEqual(straight.angle_to(offset), 0, places=4)
        aim = enemy.aim_direction(target, offset, 1.0)
        speed = enemy.projectile_speed()
        # Fly the shot and the target forward together: the shot passes close to the target.
        closest = min((enemy.pos + aim * speed * t).distance_to(target.pos + target.vel * t)
                      for t in [i / 200 for i in range(400)])
        miss = min((enemy.pos + straight * speed * t).distance_to(target.pos + target.vel * t)
                   for t in [i / 200 for i in range(400)])
        self.assertLess(closest, 20)
        self.assertGreater(miss, 60)
        half = enemy.aim_direction(target, offset, 0.5)
        self.assertLess(abs(half.angle_to(straight)), abs(aim.angle_to(straight)))

    def test_game_passes_the_difficulty_lead_to_hostiles(self):
        g = self.g
        g.state = 'flight'
        seen = []
        enemy = Enemy('raider_scout', g.player.pos + Vec2(300, 0), 1)
        g.enemies = [enemy]

        def capture(dt, target, damage_scale=1.0, lead=0.0, notice=1.0):
            seen.append(lead)
            return None, [], []
        for key in DIFFICULTY_ORDER:
            g.campaign['difficulty'] = key
            with patch.object(enemy, 'update', side_effect=capture):
                g.update(1 / 60)
            self.assertEqual(seen[-1], DIFFICULTIES[key]['lead'])

    # ------------------------------------------------------------------
    # C. Recovery fee
    # ------------------------------------------------------------------
    def destroy(self):
        self.g.state = 'flight'
        self.g.player.take_damage(10**6)
        self.g.begin_destruction()
        self.g.update_destruction(60)

    def test_recovery_fee_scales_with_difficulty_and_system(self):
        g = self.g
        for key, multiplier in (('relaxed', .5), ('standard', 1), ('hard', 1.5)):
            g.campaign['difficulty'] = key
            g.player.credits = 1000
            difficulty = g.systems[g.current_system].difficulty
            fee = round((RECOVERY_FEE_BASE + RECOVERY_FEE_STEP * difficulty) * multiplier)
            self.assertEqual(g.recovery_fee(), fee)
            self.destroy()
            self.assertEqual(g.player.credits, 1000 - fee)
            self.assertGreater(g.player.hull, 0)

    def test_recovery_fee_never_takes_more_than_you_have(self):
        self.g.campaign['difficulty'] = 'hard'
        self.g.player.credits = 30
        self.destroy()
        self.assertEqual(self.g.player.credits, 0)
        self.destroy()
        self.assertEqual(self.g.player.credits, 0)

    # ------------------------------------------------------------------
    # D. Deliveries ask for goods the destination does not sell
    # ------------------------------------------------------------------
    def test_deliveries_ask_for_goods_the_destination_does_not_sell(self):
        g = self.g
        for s in g.systems:
            s.discovered = True
        checked = 0
        for station in [s for s in g.systems if s.has_station]:
            g.current_system = g.systems.index(station)
            g.generate_system_contents(station)
            g.docked = True; g.player.pos = Vec2(g.station_pos)
            for _ in range(8):
                g.refresh_contract_board(force=True)
                for m in g.missions:
                    if m.mission_id.startswith(OFFER_PREFIX) and m.mission_type == 'delivery':
                        self.assertIsNone(g.station_buy_price(m.target, m.system_id), (m.title, m.target))
                        self.assertIn(m.target, g.wanted_goods(next(s for s in g.systems if s.system_id == m.system_id)))
                        checked += 1
        self.assertGreater(checked, 20)

    # ------------------------------------------------------------------
    # E. Fuel safety
    # ------------------------------------------------------------------
    def test_warning_before_a_jump_that_would_strand_you(self):
        g = self.g
        self.place('Kharon Belt', 91)
        ebon = self.index('Ebon Reach')
        self.assertEqual(g.stranding_warning(ebon), 'Warning: that leaves 37 credits; the cheapest jump from there to a station costs 64.')
        g.player.credits = 1000
        self.assertEqual(g.stranding_warning(ebon), '')
        # Station systems never warn: you can sell cargo there.
        self.assertEqual(g.stranding_warning(self.index('Delta Crown')), '')

    def test_free_emergency_tow_when_broke(self):
        g = self.g
        here = self.place('Ebon Reach', 10)
        tow = g.emergency_tow_target()
        self.assertIsNotNone(tow)
        stations = [s for s in g.systems if s.has_station]
        cheapest = min(jump_cost(g.systems[here], s) for s in stations)
        self.assertEqual(jump_cost(g.systems[here], g.systems[tow]), cheapest)
        self.assertEqual(g.jump_fare(tow), 0)
        self.assertEqual(g.travel_details(tow)[2], '')
        other = next(i for i, s in enumerate(g.systems) if s.has_station and i != tow)
        self.assertGreater(g.jump_fare(other), 0)
        g.jump_to_system(tow)
        self.assertEqual(g.current_system, tow)
        self.assertEqual(g.player.credits, 10)

    def test_no_tow_when_you_can_pay_or_are_at_a_station(self):
        g = self.g
        here = self.place('Ebon Reach', 1000)
        self.assertIsNone(g.emergency_tow_target())
        fare = min(jump_cost(g.systems[here], s) for s in g.systems if s.has_station)
        g.player.credits = fare
        self.assertIsNone(g.emergency_tow_target())
        self.place('Vesper-9', 0)
        self.assertIsNone(g.emergency_tow_target())

    def test_tow_is_offered_in_the_travel_menu(self):
        g = self.g
        self.place('Ebon Reach', 0)
        tow = g.emergency_tow_target()
        g.open_travel(); g.draw()
        labels = [b['label'] for b in g.ui_buttons]
        self.assertTrue(any(label.startswith(f'{tow + 1}. ') and label.endswith('free tow') for label in labels), labels)
        g.player.pos = Vec2(g.home_contact().pos)
        g.request_jump(tow)
        self.assertEqual(g.pending_confirmation['title'], 'Emergency tow')
        self.assertIn('free emergency tow', g.pending_confirmation['body'])
        g.pending_confirmation['action']()
        self.assertEqual(g.current_system, tow)


if __name__ == '__main__':
    unittest.main()
