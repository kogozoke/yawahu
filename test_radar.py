import unittest
from radar import signal,features
class RadarTests(unittest.TestCase):
 def test_early(self):
  s=dict(move=.9,mult=3,volume=20000,buy=.6,price=1); f=dict(move=1.1,mult=3,volume=40000,buy=.65,price=1)
  self.assertEqual(signal(s,f)['kind'],'EARLY_VOLUME')
 def test_fast(self):
  s=dict(move=6.89,mult=228,volume=100000,buy=.622,price=1);f=dict(move=6.74,mult=85,volume=100000,buy=.62,price=1)
  self.assertEqual(signal(s,f)['kind'],'FAST_MOVE')
 def test_futures_only(self):
  f=dict(move=-3,mult=7,volume=50000,buy=.29,price=1)
  self.assertEqual(signal(None,f)['kind'],'FUTURES_ONLY_FAST')
 def test_skip_low_volume(self):
  f=dict(move=2,mult=1,volume=50000,buy=.7,price=1)
  self.assertIsNone(signal(None,f))
 def test_incomplete_history(self): self.assertIsNone(features({},0))
if __name__=='__main__':unittest.main()
