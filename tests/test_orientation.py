"""Rendered nose, tail, and projectile spawn agree in screen coordinates."""
import os
os.environ['SDL_VIDEODRIVER']='dummy'
import unittest
from collections import defaultdict
from types import SimpleNamespace
import pygame
import main
from paint import Livery

class OrientationTests(unittest.TestCase):
    def setUp(self):
        pygame.display.init();pygame.display.set_mode((320,320));pygame.font.init()
        self.marker=pygame.Surface((76,76),pygame.SRCALPHA)
        # Distinct nose marker above center; no knowledge of the rotation formula.
        pygame.draw.rect(self.marker,(255,0,0),(35,3,6,10))
        pygame.draw.rect(self.marker,(0,255,0),(35,63,6,10))
        self.screen=pygame.Surface((320,320),pygame.SRCALPHA)
        self.center=pygame.Vector2(160,160)

    def centroid(self,color):
        points=[pygame.Vector2(x,y) for y in range(320) for x in range(320) if self.screen.get_at((x,y))[:3]==color]
        self.assertTrue(points)
        return sum(points,pygame.Vector2())/len(points)

    def test_player_rendered_nose_and_tail_match_shots_in_eight_directions(self):
        for heading in range(-180,180,45):
            with self.subTest(heading=heading):
                p=main.Player();p.pos=self.center.copy();p.angle=heading
                self.screen.fill((0,0,0,0))
                p.draw(self.screen,pygame.Vector2(),SimpleNamespace(livery=Livery({p.ship_id:self.marker})))
                shot=p.fire();forward=(shot.pos-p.pos).normalize()
                nose=self.centroid((255,0,0))-p.pos
                tail=self.centroid((0,255,0))-p.pos
                self.assertGreater(nose.normalize().dot(forward),.995)
                self.assertLess(tail.normalize().dot(forward),-.995)
                self.assertGreater((shot.pos-p.pos).length(),nose.length())
                self.assertGreater(shot.vel.normalize().dot(forward),.999)

    def test_mouse_aim_and_every_hull_use_same_forward_direction(self):
        for sid in main.SHIP_HULLS:
            for aim in (pygame.Vector2(250,160),pygame.Vector2(160,70),pygame.Vector2(70,160),pygame.Vector2(160,250)):
                with self.subTest(hull=sid,aim=aim):
                    p=main.Player();p.ship_id=sid;p.pos=self.center.copy()
                    p.update(0,defaultdict(bool),aim,False)
                    self.screen.fill((0,0,0,0))
                    p.draw(self.screen,pygame.Vector2(),SimpleNamespace(livery=Livery({sid:self.marker})))
                    self.assertGreater((self.centroid((255,0,0))-p.pos).normalize().dot((aim-p.pos).normalize()),.995)
                    shot=p.fire()
                    self.assertGreater((shot.pos-p.pos).normalize().dot((aim-p.pos).normalize()),.999)

    def test_enemy_rendering_uses_same_nose_direction(self):
        enemy=main.Enemy('raider_scout',self.center)
        font=pygame.font.Font(None,16)
        for heading in (0,90,180,-90):
            enemy.angle=heading;self.screen.fill((0,0,0,0))
            enemy.draw(self.screen,pygame.Vector2(),SimpleNamespace(enemies={enemy.kind:self.marker}),font)
            direction=pygame.Vector2(1,0).rotate(heading)
            # Enemy health bars are red too, so restrict marker detection to ship bounds.
            points=[pygame.Vector2(x,y) for y in range(125,196) for x in range(125,196) if self.screen.get_at((x,y))[:3]==(255,0,0)]
            nose=sum(points,pygame.Vector2())/len(points)-enemy.pos
            self.assertGreater(nose.normalize().dot(direction),.995)

if __name__=='__main__':unittest.main()
