import json, tempfile, unittest
from pathlib import Path
from omni.modules.social_analytics import (
    ChannelMetrics, PostMetrics, best_posts, build_grok_prompt,
    channel_growth, engagement_rate, growth_percent, import_metrics,
    parse_csv, parse_json, parse_number, summarize_channels)

CSV = ("platform,followers,views,likes,comments,shares,posts\n"
       "YouTube,\"1,000\",50000,800,100,100,20\n"
       "X,2k,10000,300,50,50,40\n")
POSTS = [PostMetrics("small", "YouTube", views=100, likes=5, comments=1),
         PostMetrics("big", "YouTube", views=10000, likes=500, comments=50,
                     shares=50),
         PostMetrics("niche", "X", views=200, likes=40, comments=10)]

class TestMetrics(unittest.TestCase):
    def test_parse_number(self):
        self.assertEqual(parse_number("1,234"), 1234)
        self.assertEqual(parse_number("1.2k"), 1200)
        self.assertEqual(parse_number("3M"), 3_000_000)
        self.assertEqual(parse_number(""), 0); self.assertEqual(parse_number(None), 0)
    def test_engagement_rate(self):
        c = ChannelMetrics("YouTube", followers=1000, views=10000,
                           likes=80, comments=10, shares=10, posts=5)
        self.assertEqual(c.engagement, 100)
        self.assertEqual(c.engagement_rate(), 10.0)          # % of followers
        self.assertEqual(engagement_rate(c, by="views"), 1.0)
        self.assertEqual(ChannelMetrics("X").engagement_rate(), 0.0)
        self.assertEqual(POSTS[2].engagement_rate, 25.0)
    def test_growth(self):
        self.assertEqual(growth_percent(1100, 1000), 10.0)
        self.assertEqual(growth_percent(900, 1000), -10.0)
        self.assertIsNone(growth_percent(100, 0))
        g = channel_growth(ChannelMetrics("X", followers=1100, likes=55),
                           ChannelMetrics("X", followers=1000, likes=50))
        self.assertEqual(g["followers"], 10.0); self.assertEqual(g["likes"], 10.0)
    def test_best_posts(self):
        self.assertEqual([p.title for p in best_posts(POSTS, n=2)],
                         ["big", "niche"])
        self.assertEqual(best_posts(POSTS, n=1, by="engagement_rate")[0].title,
                         "niche")
        with self.assertRaises(ValueError): best_posts(POSTS, by="nope")

class TestImport(unittest.TestCase):
    def test_csv(self):
        channels = parse_csv(CSV)
        self.assertEqual([c.platform for c in channels], ["YouTube", "X"])
        self.assertEqual(channels[0].followers, 1000)
        self.assertEqual(channels[1].followers, 2000)
        self.assertEqual(channels[0].engagement, 1000)
    def test_json_with_post_list(self):
        text = json.dumps({"channels": [{
            "platform": "YouTube", "subscribers": 500, "views": 9000,
            "likes": 400, "comments": 40, "shares": 10,
            "posts": [{"title": "Ep 1", "views": 5000, "likes": 300,
                       "comments": 30, "shares": 5},
                      {"title": "Ep 2", "views": 4000, "likes": 100,
                       "comments": 10, "shares": 5}]}]})
        (c,) = parse_json(text)
        self.assertEqual((c.followers, c.posts, len(c.post_list)), (500, 2, 2))
        self.assertEqual(best_posts([c], n=1)[0].title, "Ep 1")
        self.assertEqual(best_posts([c], n=1)[0].platform, "YouTube")
    def test_import_metrics_by_suffix(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "m.csv"; p.write_text(CSV)
            self.assertEqual(len(import_metrics(p)), 2)
            q = Path(td) / "m.txt"; q.write_text(CSV)
            with self.assertRaises(ValueError): import_metrics(q)
    def test_summary(self):
        s = summarize_channels(parse_csv(CSV))
        self.assertEqual(s["totals"]["followers"], 3000)
        self.assertEqual(s["best_platform_by_engagement_rate"], "YouTube")

class TestPrompt(unittest.TestCase):
    def test_grok_prompt_contents(self):
        channels = parse_csv(CSV)
        channels[0].post_list = POSTS[:2]
        prev = [ChannelMetrics("YouTube", followers=500, views=25000,
                               likes=400, comments=50, shares=50, posts=18)]
        prompt = build_grok_prompt(channels, goal="grow subscribers",
                                   previous=prev)
        for needle in ("YouTube", "followers=1000", "engagement_rate=100.00%",
                       "grow subscribers", "+100.00%", "big",
                       "Do not invent metrics"):
            self.assertIn(needle, prompt)
    def test_prompt_empty_channels(self):
        self.assertIn("optimization plan", build_grok_prompt([]))

if __name__ == "__main__":
    unittest.main()
