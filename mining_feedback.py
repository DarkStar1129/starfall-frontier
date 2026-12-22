"""Transient extraction feedback; predictions use the same yield plan as recovery."""
import math
import pygame
from rendering import draw
from visual_fx import add_glow
from interface import CYAN, YELLOW, GREEN

RESOURCE_ORDER = ('scrap', 'engine_parts', 'shield_parts', 'weapon_parts', 'ore')


def planned_yield(stock, capacity, units):
    budget = max(0, min(units, math.floor(capacity)))
    result = {}
    for key in RESOURCE_ORDER:
        amount = min(stock.get(key, 0), budget)
        if amount:
            result[key] = amount
            budget -= amount
    return result


def yield_label(yielded):
    return ', '.join(f'{n} {key.replace("_", " ")}' for key,n in yielded.items())


class ExtractionFeedbackMixin:
    def reset_extraction_feedback(self):
        self.industry_time = 0.0
        self.extraction_feedback = dict(identity='', reason='', last={}, total=0, pulse=0.0, cargo_warned=False)

    def feedback_for(self, poi):
        if self.extraction_feedback['identity'] != poi.resource_id:
            self.extraction_feedback = dict(identity=poi.resource_id, reason='', last={}, total=0, pulse=0.0, cargo_warned=False)
        return self.extraction_feedback

    def tick_extraction_feedback(self, dt):
        if self.state != 'flight' or self.show_map: return
        self.industry_time += max(0,dt)
        self.extraction_feedback['pulse'] = max(0,self.extraction_feedback['pulse']-max(0,dt))

    def record_extraction_yield(self, poi, yielded):
        feedback = self.feedback_for(poi)
        feedback['last'] = dict(yielded)
        feedback['total'] += sum(yielded.values())
        feedback['pulse'] = 1.6
        capacity = self.player.stats['cargo_max']
        if self.player.cargo_used >= capacity*.9 and not feedback['cargo_warned'] and not poi.resolved:
            feedback['cargo_warned'] = True
            if self.player.cargo_used < capacity:
                self.notify('Cargo at least 90% full. Finish this run or store supplies at a station.',4,YELLOW)

    def extraction_context(self):
        poi = self.extraction_target
        if poi is None:
            contact = self.selected_contact()
            if contact and contact.kind=='poi' and contact.obj.resource_id: poi=contact.obj
        return poi if poi in self.pois else None

    def extraction_readout(self, poi):
        """Read-only UI model. Drawing never changes resources, timers, or RNG."""
        active = self.extraction_target is poi
        selected = self.resource_tool(poi.resource_kind)
        tool = selected[1] if selected else None
        free = max(0, math.floor(self.player.stats['cargo_max']-self.player.cargo_used))
        next_yield = planned_yield(poi.resource_stock,free,tool['units']) if tool else {}
        problem = self.extraction_problem(poi)
        feedback = self.extraction_feedback if self.extraction_feedback['identity']==poi.resource_id else None
        state = 'COMPLETE' if poi.resolved else 'ACTIVE' if active else 'BLOCKED' if problem else 'STOPPED' if feedback and feedback['reason'] else 'READY'
        if poi.resolved:
            detail = 'Deposit depleted. Choose another resource contact.'
        elif not active:
            detail = problem or (feedback['reason'] if feedback else '') or (selected[0]+' ready.' if selected else '')
        elif feedback and feedback['last']:
            detail = 'Last: +'+yield_label(feedback['last'])+f" | Run: {feedback['total']} units"
        else:
            detail = (selected[0] if selected else '')+' working...'
        return dict(active=active,state=state,tool=tool,next_yield=next_yield,
                    seconds=max(0,(1-poi.resource_progress)*tool['seconds']) if tool and not poi.resolved else 0,
                    free=free,remaining=sum(poi.resource_stock.values()),progress=poi.resource_progress,
                    distance=self.player.pos.distance_to(poi.pos),cargo_fraction=self.player.cargo_used/max(1,self.player.stats['cargo_max']),
                    detail=detail,can_start=not active and not problem)

    def extraction_beam_points(self, poi):
        # Surface contact, rather than a line running through the middle of a rock.
        delta = poi.pos-self.player.pos
        if delta.length_squared()<1: return None
        distance = delta.length();direction = delta/distance
        start = self.player.pos+direction*min(25,distance*.2)
        end = poi.pos-direction*min(32,distance*.3)
        return start-self.camera,end-self.camera

    def draw_extraction_effects(self):
        if self.state!='flight' or self.show_map or self.player.hull<=0: return
        poi = self.extraction_target
        if poi is not None and poi in self.pois and not self.extraction_problem(poi):
            points = self.extraction_beam_points(poi)
            if points:
                start,end = points
                mining = poi.resource_kind=='mining'
                color = CYAN if mining else YELLOW
                shadow = (24,72,92) if mining else (90,65,25)
                draw.line(self.screen,shadow,start,end,6)
                draw.line(self.screen,color,start,end,2)
                for t in (.25,.5,.75):
                    add_glow(self.screen,start.lerp(end,t),10,color,.35)
                add_glow(self.screen,end,24,color,.65 if self.settings["reduce_flashes"] else .65+.2*math.sin(self.industry_time*20))
                add_glow(self.screen,start,12,color,.5)
                # Moving packets and small contact sparks: no gameplay RNG or particles to save.
                for i in range(3):
                    t = (self.industry_time*(.8 if mining else -.6)+i/3)%1
                    draw.circle(self.screen,(220,248,255) if mining else (255,239,192),start.lerp(end,t),2)
                for i in range(5):
                    angle = self.industry_time*4+i*math.tau/5
                    reach = 5+6*((self.industry_time*2+i*.19)%1)
                    off=pygame.Vector2(math.cos(angle),math.sin(angle))*reach
                    draw.line(self.screen,color,end+off*.4,end+off,1)
                draw.circle(self.screen,color,end,3)
        feedback = self.extraction_feedback
        if feedback['pulse']<=0 or not feedback['last']: return
        last = next((p for p in self.pois if p.resource_id==feedback['identity']),None)
        if last is None: return
        position = last.pos-self.camera+pygame.Vector2(-42,-56-(1.6-feedback['pulse'])*16)
        # One bounded label, refreshed by a cycle, rather than an accumulating floater list.
        self.text('+'+yield_label(feedback['last']),position.x,position.y,300,GREEN,self.small,2)
