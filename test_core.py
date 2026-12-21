#!/usr/bin/env python3
"""Локальные проверки геометрии и Telegram через заглушку, без сети и БД."""
import copy
import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET
from core import Route, check, PASSED, BLOCKED, UNKNOWN
from bot import dispatch

SAMPLE=json.loads(Path(__file__).with_name("sample_plan.json").read_text(encoding="utf-8"))


class GeometryTests(unittest.TestCase):
    def data(self):
        return copy.deepcopy(SAMPLE)

    def test_given_path(self):
        self.assertEqual(check(self.data())["status"],PASSED)

    def test_search(self):
        data=self.data()
        del data["poses"]
        route=Route(data)
        result=route.calculate()
        self.assertEqual(result["status"],PASSED)
        self.assertTrue(route.verify(result["poses"]))

    def test_start_and_end_match(self):
        data=self.data(); data["poses"][0][0]+=0.3
        with self.assertRaises(ValueError):
            check(data)

    def test_blocked_opening(self):
        data=self.data(); data["mandatory_clear_width"]=0.70
        self.assertEqual(check(data)["status"],BLOCKED)

    def test_width_equal_not_proof(self):
        data=self.data(); data["mandatory_clear_width"]=0.78
        self.assertEqual(check(data)["status"],UNKNOWN)

    def test_unknown_for_collision(self):
        data=self.data(); data["obstacles"]=[[[2.6,.7],[3.1,.7],[3.1,1.5],[2.6,1.5]]]
        self.assertEqual(check(data)["status"],UNKNOWN)

    def test_intermediate_collision(self):
        data={"floor":[[0,0],[2.2,0],[2.2,1.9],[0,1.9]],"obstacles":[],
              "sofa":{"length":1.8,"width":.78,"gap":0},"start":[1.1,.95,0],"goal":[1.1,.95,90]}
        model=Route(data)
        self.assertTrue(model.safe(model.start))
        self.assertTrue(model.safe(model.goal))
        self.assertFalse(model.edge_safe(model.start,model.goal))

    def test_midpoint_obstacle(self):
        data={"floor":[[0,0],[5,0],[5,3],[0,3]],"obstacles":[[[2.3,1.2],[2.7,1.2],[2.7,1.8],[2.3,1.8]]],
              "sofa":{"length":1.2,"width":.6,"gap":.05},"start":[1,1.5,0],"goal":[4,1.5,0]}
        model=Route(data)
        self.assertTrue(model.safe(model.start))
        self.assertTrue(model.safe(model.goal))
        self.assertFalse(model.edge_safe(model.start,model.goal))

    def test_search_detour_around_obstacle(self):
        data={"floor":[[0,0],[5,0],[5,3],[0,3]],"obstacles":[[[2.3,1.2],[2.7,1.2],[2.7,1.8],[2.3,1.8]]],
              "sofa":{"length":1.2,"width":.6,"gap":.05},"start":[1,1.5,0],"goal":[4,1.5,0]}
        model=Route(data)
        result=model.calculate()
        self.assertEqual(result["status"],PASSED)
        self.assertGreater(result["expanded"],1)
        self.assertTrue(model.verify(result["poses"]))

    def test_start_pose_collision(self):
        data=self.data(); data["start"]=[0.02,1,0]; data["poses"][0]=data["start"]
        self.assertEqual(check(data)["status"],UNKNOWN)

    def test_svg(self):
        result=check(self.data())
        svg=ET.fromstring(result["svg"])
        self.assertTrue(svg.tag.endswith("svg"))
        self.assertIn(PASSED,result["svg"])

    def test_self_intersection(self):
        data=self.data(); data["floor"]=[[0,0],[2,2],[2,0],[0,2]]
        with self.assertRaises(ValueError):
            check(data)

    def test_missing_gap(self):
        data=self.data(); del data["sofa"]["gap"]
        with self.assertRaises(ValueError):
            check(data)

    def test_nan(self):
        data=self.data(); data["sofa"]["gap"]=float("nan")
        with self.assertRaises(ValueError):
            check(data)

    def test_bool_not_number(self):
        data=self.data(); data["sofa"]["length"]=True
        with self.assertRaises(ValueError):
            check(data)

    def test_floor_too_large(self):
        data=self.data(); data["floor"]=[[0,0],[13,0],[13,2],[0,2]]
        with self.assertRaises(ValueError):
            check(data)


class FakeTelegram:
    def __init__(self):
        self.calls=[]
    def call(self,name,data):
        self.calls.append((name,data))
    def document(self,chat,svg,caption):
        self.calls.append(("document",{"chat":chat,"svg":svg,"caption":caption}))


class TelegramTests(unittest.TestCase):
    def setUp(self):
        self.fake=FakeTelegram()
    def update(self,text,chat=42,kind="private"):
        return {"update_id":123,"message":{"chat":{"id":chat,"type":kind},"text":text}}
    def calculate(self,rid,data):
        self.assertEqual(rid,"tg-123")
        return check(data)
    def test_unknown_chat(self):
        self.assertEqual(dispatch(self.update("/start",99),42,self.fake,self.calculate),"ignored")
        self.assertFalse(self.fake.calls)
    def test_group(self):
        self.assertEqual(dispatch(self.update("/start",42,"group"),42,self.fake,self.calculate),"ignored")
        self.assertFalse(self.fake.calls)
    def test_help(self):
        self.assertEqual(dispatch(self.update("/start"),42,self.fake,self.calculate),"help")
        self.assertEqual(self.fake.calls[0][0],"sendMessage")
    def test_bad_json(self):
        self.assertEqual(dispatch(self.update("{wrong"),42,self.fake,self.calculate),"invalid")
        self.assertIn("НУЖЕН ЗАМЕР",self.fake.calls[0][1]["text"])
    def test_document(self):
        self.assertEqual(dispatch(self.update(json.dumps(SAMPLE)),42,self.fake,self.calculate),"processed")
        self.assertEqual(self.fake.calls[0][0],"document")
        self.assertIn(PASSED,self.fake.calls[0][1]["caption"])


if __name__=="__main__":
    unittest.main()
