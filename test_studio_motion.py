"""驗證新動作的腳底、切換與場景走道範圍。"""
import unittest

from actor_art import actor_frame, artwork
from companion import STATES
from character_library import BASE_CHARACTERS, CHARACTERS, ROOT
from studio import use_preset_members
from studio_ui import preview_frames
from studio_motion import ACTIONS, FLOORS, StudioMotion


class MotionCheck(unittest.TestCase):
    def setUp(self):
        self.stage = StudioMotion(seed=3)
        self.names = ['甲','乙']
        self.now = 1.0
        self.actors = self.stage.update('客廳', self.names, self.now)

    def advance(self, seconds, scene='客廳'):
        for _ in range(round(seconds/.035)):
            self.now += .035
            self.stage.update(scene, self.names, self.now)

    def test_turn_rear_preview_status_and_resume(self):
        actor = self.actors['甲']
        self.assertTrue(self.stage.play('甲','back',self.now))
        self.assertEqual(actor.frame(self.now)[0],'turn')
        self.advance(.4)
        self.assertTrue(actor.frame(self.now)[1].startswith('back'))
        self.assertNotIn('crouch', ACTIONS.values())
        for state in STATES:
            self.assertTrue(self.stage.show_status('甲',state,self.now))
            self.advance(.4)
            self.assertEqual(actor.frame(self.now)[0],state)
        self.assertTrue(self.stage.show_status('甲','live',self.now))
        self.assertEqual(actor.frame(self.now)[0],'idle')

    def test_walk_frames_and_floor(self):
        actor = self.actors['甲']
        self.actors['乙'].next_idle = self.now+15
        start = actor.x, actor.y
        self.assertTrue(self.stage.play('甲','walk',self.now))
        self.advance(.8)
        self.assertEqual(actor.frame(self.now)[0],'walk')
        self.assertNotEqual(start,(actor.x,actor.y))
        self.advance(4,'辦公室')
        ground = FLOORS['辦公室']
        self.assertTrue(all(ground[0]<=a.y<=ground[1] and .13<=a.x<=.87
                            for a in self.actors.values()))

    def test_conversation_meets_and_faces_partner(self):
        actor, partner = self.actors.values()
        actor.x, actor.y = .22, .8
        partner.x, partner.y = .65, .8
        self.assertTrue(self.stage.play('甲','talk',self.now))
        self.assertTrue(actor.route)
        for _ in range(145):
            self.advance(.035)
            if actor.frame(self.now)[0]=='talk':
                break
        self.assertEqual(actor.frame(self.now)[0:2],('talk','right'))
        self.assertEqual(partner.frame(self.now)[0:2],('idle','left'))
        self.assertTrue(actor.speech(self.now).endswith(('？','。')))
        self.assertEqual(partner.speech(self.now),'')
        self.advance(3.5)
        self.assertEqual(partner.frame(self.now)[0:2],('talk','left'))
        self.assertTrue(partner.speech(self.now).endswith('。'))
        self.assertAlmostEqual(partner.x-actor.x,.155)

    def test_presets_remain_explicit_when_automatic_ai_is_enabled(self):
        actor, partner = self.actors.values()
        actor.x,actor.y,partner.x,partner.y = .3,.8,.62,.8
        self.stage.generated_only=True
        self.assertTrue(self.stage.play('甲','talk',self.now,preset=True))
        self.advance(3.1)
        self.assertTrue(actor.line)
        self.assertFalse(actor.speech_ai)

    def test_new_walk_assets_alpha_and_stable_idle(self):
        for who in BASE_CHARACTERS:
            with self.subTest(who=who):
                self.assertEqual(actor_frame(who,'idle','right',0).tobytes(),
                                 actor_frame(who,'idle','right',7).tobytes())
                for name in ('walk.webp','walk-back.webp'):
                    frames=artwork(who,name)
                    self.assertEqual(len(frames),4)
                    self.assertEqual(len({fr.tobytes() for fr in frames}),4)
                    for fr in frames:
                        a=fr.getchannel('A')
                        self.assertEqual(fr.size,(128,128))
                        self.assertEqual(fr.getbbox()[3],126)
                        self.assertEqual(a.crop((0,126,128,128)).getbbox(),None)
                        self.assertEqual(set(a.tobytes()),{0,255})

    def test_turn_silhouette_changes_without_moving_feet(self):
        for who in BASE_CHARACTERS:
            for direction in ('right','back-left'):
                with self.subTest(who=who,direction=direction):
                    frames = [actor_frame(who,'turn',direction,i) for i in range(4)]
                    boxes = [frame.getbbox() for frame in frames]
                    self.assertEqual(len({f.tobytes() for f in frames}),4)
                    self.assertEqual(len({box[3] for box in boxes}),1)

    def test_packaged_presets_and_each_original_preview(self):
        self.assertEqual(set(CHARACTERS), {'arei','xiaolin','xiaonai','xiaozi','ling','tuer'})
        self.assertFalse((ROOT/'assets'/'characters').exists())
        for code in BASE_CHARACTERS:
            with self.subTest(code=code):
                self.assertFalse((ROOT/'assets'/code/'outfits').exists())
                self.assertFalse((ROOT/'assets'/code/'outfit_motions').exists())
                for pose in ('idle','walk','walk-back', 'turn','back','talk', *STATES[1:]):
                    frames=preview_frames(ROOT,code,pose)
                    self.assertTrue(frames)
                    self.assertTrue(all(image.getbbox() and delay>0 for image,delay in frames))

    def test_studio_keeps_identity_and_ai_when_migrating_legacy_outfit(self):
        member = dict(id='stable-id',name='撰稿甲',role='撰寫',provider='Ollama',model='qwen3',
                      character_id='xiaozi-02',appearance='舊服裝名稱')
        settings = dict(members=[member],scene_outfits={'xiaozi':'舊服裝'},
                        profile_settings={'xiaozi-02':{}},folder='既有專案')
        use_preset_members(settings)
        self.assertEqual(member,dict(id='stable-id',name='撰稿甲',role='撰寫',provider='Ollama',
                                     model='qwen3',character_id='xiaozi',appearance='小紫'))
        self.assertNotIn('scene_outfits',settings)
        self.assertNotIn('profile_settings',settings)
        self.assertEqual(settings['folder'],'既有專案')
        use_preset_members(settings)
        self.assertEqual(member['character_id'],'xiaozi')


if __name__=='__main__':
    unittest.main()
