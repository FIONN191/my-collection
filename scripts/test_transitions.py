"""Offline regression tests. Use temporary projects only."""
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image
from build_gallery import build
from check_transitions import check_prompt, DEFAULT, TEXT, verify


class TestTransitions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / 'gallery.json'
        post = dict(title='Made with @fotor', tags=['#fotor'], basis='test')
        self.doc = dict(name='gallery', date='test', stage='test', instagram=post, tiktok=post,
                        images=[], video_prompt=DEFAULT.read_text().strip())
        for i,title in enumerate(['玛莎','棕熊','熊猫 · 蒸汽列车','罗茜 · 音乐盒',
                                  '双狼 · 救护车','达莎 · 摩天轮','小企鹅','一月小魔法师']):
            file = f'{i+1:02}.png'
            Image.new('RGB',(9,16),(i,20,30)).save(self.root/file)
            self.doc['images'].append(dict(src=file,title=title,label='展室',prompt='只用于首帧'))
        self.doc['images'][4].update(subject='Wolves',room='松林修车库',transition_terms=['灰毛搭档'])

    def save(self):
        self.source.write_text(json.dumps(self.doc))

    def test_pairs(self):
        text,pairs=check_prompt(self.doc)
        self.assertEqual(len(pairs),7)
        self.assertEqual([p['from'] for p in pairs],[f'{i:02}.png' for i in range(1,8)])
        self.assertEqual([p['to'] for p in pairs],[f'{i:02}.png' for i in range(2,9)])
        self.assertEqual([p['start'] for p in pairs],['original']+['previous_decoded_last_frame']*6)
        self.assertIn('@image1',text)
        self.assertIn('@image2',text)

    def test_forbidden(self):
        clean=self.doc['video_prompt']
        for bad in ('两只狼','两 只 狼','两位真人','三个角色','双狼始终是同一个展位的搭档','灰毛搭档',
                    '松林修车库','蒸汽列车','车轮不转动','罗茜挥手','WOLVES','扇动翅膀',
                    '@image3','【主题】','同上','螺旋桨和钟针'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_prompt(dict(self.doc,video_prompt=clean+bad))
        with self.assertRaises(ValueError):
            check_prompt(dict(self.doc,video_prompt=clean.replace('@image2','@image20')))
        with self.assertRaises(ValueError):
            check_prompt(dict(self.doc,video_prompt='@image1 @image2'))

    def test_pair_diagnostic_and_preservation(self):
        self.doc['video_prompt']+='双狼始终是同一个展位的搭档，另一只只转头。'
        self.save()
        page=self.root/'gallery.html'
        page.write_text('previous')
        with self.assertRaisesRegex(ValueError,'03.png → 04.png 引用其他展位 双狼'):
            build(self.source)
        self.assertEqual(page.read_text(),'previous')

    def test_build_and_bad_copy(self):
        self.doc.pop('video_prompt')
        self.save()
        page=build(self.source)
        original=page.read_bytes()
        def corrupt(html):
            return html.replace('writeText(value)','writeText(value+"串词")')
        with self.assertRaisesRegex(ValueError,'Copied transition prompt differs'):
            build(self.source,customize=corrupt)
        self.assertEqual(page.read_bytes(),original)
        (self.root/TEXT).write_text('stale')
        with self.assertRaisesRegex(ValueError,'不一致'):
            verify(self.doc,self.root,page)
        self.assertEqual(page.read_bytes(),original)

    def test_swapped_frames(self):
        self.save()
        page=build(self.source)
        self.doc['images'][2],self.doc['images'][3]=self.doc['images'][3],self.doc['images'][2]
        with self.assertRaisesRegex(ValueError,'Wrong frame'):
            verify(self.doc,self.root,page)


if __name__=='__main__':
    unittest.main()
