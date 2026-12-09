"""Planning and confirmed travel preserve the game's actual discovery and fee rules."""
import copy
import json
import os
import random
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
os.environ['SDL_VIDEODRIVER']='dummy'
import main
from route_planner import empty_route, plan_route, validate_route, jump_cost


def system(i,x,y,difficulty=1,known=False):
    return SimpleNamespace(system_id=f's{i}',x=x,y=y,difficulty=difficulty,hazard='Clear',discovered=known)


class RouteAlgorithmTests(unittest.TestCase):
    def test_uncharted_destination_uses_future_revelation_and_real_costs(self):
        systems=[system(0,0,0,known=True),system(1,300,0),system(2,620,0)]
        route=dict(stops=['s2'],mode='fewest');before=copy.deepcopy([vars(s) for s in systems]);rng=random.getstate()
        legs,error=plan_route(systems,0,route)
        self.assertFalse(error);self.assertEqual([l['target'] for l in legs],[1,2])
        known={0}
        for leg in legs:
            a,b=systems[leg['source']],systems[leg['target']]
            self.assertTrue(leg['target'] in known or ((b.x-a.x)**2+(b.y-a.y)**2)**.5<=310)
            self.assertEqual(leg['cost'],jump_cost(a,b))
            known.update(i for i,s in enumerate(systems) if ((s.x-b.x)**2+(s.y-b.y)**2)**.5<330)
        self.assertEqual(before,[vars(s) for s in systems]);self.assertEqual(rng,random.getstate())

    def test_safer_preference_avoids_high_threat_transit_and_modes_are_stable(self):
        systems=[system(0,0,0,known=True),system(1,280,0,5),system(2,250,150,1),system(3,540,0,1)]
        for mode in ('fewest','cheapest','safer'):
            legs,error=plan_route(systems,0,dict(stops=['s3'],mode=mode))
            self.assertFalse(error);self.assertEqual(legs[-1]['target'],3)
            self.assertEqual(legs,plan_route(systems,0,dict(stops=['s3'],mode=mode))[0])
            if mode in ('cheapest','safer'):self.assertEqual(legs[0]['target'],2)

    def test_ordered_return_trip_and_disconnected_destination(self):
        systems=[system(0,0,0,known=True),system(1,250,0),system(2,500,0)]
        legs,error=plan_route(systems,0,dict(stops=['s2','s0'],mode='fewest'))
        self.assertFalse(error);self.assertEqual([l['target'] for l in legs if l['stop']],[2,0])
        systems.append(system(3,3000,0))
        self.assertTrue(plan_route(systems,0,dict(stops=['s3'],mode='fewest'))[1])


class RouteGameTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.g=main.Game((1280,720),data_dir=self.temp.name,start_menu=False,audio_enabled=False)
        self.g.settings['autosave']=False;self.g.player.credits=10000
        self.addCleanup(main.pygame.quit)

    def test_confirmed_multihop_travel_charges_exactly_and_advances_stops(self):
        g=self.g;g.add_route_stop(11);g.add_route_stop(0)
        start=g.player.credits;jumps=0
        while g.travel_route['stops']:
            legs,error=g.route_plan();self.assertFalse(error)
            leg=legs[0];before=g.player.credits;old=g.current_system
            g.player.pos=g.home_contact().pos.copy();g.open_menu('route_planner')
            g.request_route_jump();self.assertEqual(g.state,'confirm');self.assertEqual(g.current_system,old)
            g.confirm_action();self.assertEqual(g.current_system,leg['target'])
            self.assertEqual(g.player.credits,before-leg['cost']);g.validate_save(g.snapshot())
            jumps+=1;self.assertLess(jumps,20)
        self.assertEqual(g.current_system,0);self.assertLess(g.player.credits,start)
        self.assertTrue(any('Route complete' in n.text for n in g.notifications))

    def test_credits_departure_cancel_and_detour_keep_queue(self):
        g=self.g;g.add_route_stop(11);stops=list(g.travel_route['stops'])
        g.player.credits=0;g.open_menu('route_planner');g.request_route_jump()
        self.assertEqual(g.current_system,0);self.assertEqual(g.travel_route['stops'],stops)
        g.player.credits=10000;g.player.pos=main.Vec2(4500,4500);g.request_route_jump();g.confirm_action()
        self.assertEqual(g.current_system,0);self.assertIsNotNone(g.maneuver)
        g.cancel_maneuver();g.player.pos=g.home_contact().pos.copy();g.request_route_jump();g.back()
        self.assertEqual(g.current_system,0);self.assertEqual(g.travel_route['stops'],stops)
        g.systems[1].discovered=True;g.jump_to_system(1)
        self.assertEqual(g.travel_route['stops'],stops)
        legs,error=g.route_plan();self.assertFalse(error);self.assertEqual(legs[0]['source'],1)

    def test_save_reload_and_old_save_import(self):
        g=self.g;g.add_route_stop(11);g.add_route_stop(0);g.cycle_route_mode();g.cycle_route_mode()
        route=copy.deepcopy(g.travel_route);self.assertTrue(g.save_game());g.clear_route();self.assertTrue(g.load_game())
        self.assertEqual(g.travel_route,route);self.assertEqual(g.current_system,0)
        data=g.snapshot();data['version']=13;data.pop('travel_route')
        g.save_path().write_text(json.dumps(data));self.assertTrue(g.load_game())
        self.assertEqual(g.travel_route,empty_route());self.assertTrue(g.save_game())
        self.assertEqual(json.loads(g.save_path().read_text())['version'],main.SAVE_VERSION)

    def test_invalid_route_rejected_and_edit_limits(self):
        g=self.g;self.assertFalse(g.add_route_stop(0))
        for index in range(1,7):self.assertTrue(g.add_route_stop(index))
        self.assertFalse(g.add_route_stop(7));self.assertFalse(g.add_route_stop(1))
        base=g.snapshot()
        for route in (None,dict(stops=['bad'],mode='fewest'),dict(stops=['sys_1']*2,mode='fewest'),dict(stops=['sys_0'],mode='fewest'),dict(stops=[],mode='warp')):
            bad=copy.deepcopy(base);bad['travel_route']=route
            with self.assertRaises(ValueError):g.validate_save(bad)
        self.assertEqual(g.travel_route,base['travel_route'])
        g.remove_route_stop();self.assertEqual(len(g.travel_route['stops']),5)
        g.clear_route();self.assertFalse(g.travel_route['stops'])

    def test_real_mouse_planner_add_and_escape_at_large_text(self):
        g=self.g;g.settings['text_scale']=1.3;g.refresh_fonts();g.open_travel();g.draw()
        def click(label):
            g.draw();button=next(b for b in g.ui_buttons if b['label']==label)
            rect=g.viewport();x,y=button['rect'].center;pos=(round(rect.x+x/1280*rect.w),round(rect.y+y/720*rect.h))
            main.pygame.event.clear();main.pygame.event.post(main.pygame.event.Event(main.pygame.MOUSEBUTTONDOWN,button=1,pos=pos));g.handle_events()
        click('Route planner');self.assertEqual(g.state,'route_planner')
        click('Add stop');self.assertEqual(len(g.travel_route['stops']),1)
        click('Preference: Fewest jumps');self.assertEqual(g.travel_route['mode'],'cheapest')
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN,key=main.pygame.K_EQUALS,mod=0));g.handle_events()
        self.assertEqual(g.route_selection,11)
        g.open_travel();self.assertEqual(g.sector_selection,g.route_plan()[0][0]['target'])
        g.open_route_planner()
        main.pygame.event.post(main.pygame.event.Event(main.pygame.KEYDOWN,key=main.pygame.K_ESCAPE,mod=0));g.handle_events()
        self.assertEqual(g.state,'sector');self.assertFalse(g.projectiles)


if __name__=='__main__':unittest.main()
