import tempfile
import unittest
from pathlib import Path

from instagraph.db import GraphDB


class RouteSearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = GraphDB(Path(self.tmp.name) / "graph.db")

    def tearDown(self):
        self.db.conn.close()
        self.tmp.cleanup()

    def users(self, *pks):
        self.db.upsert_users([{"pk": pk, "username": pk} for pk in pks], 0)

    def mutual(self, *pairs):
        self.db.add_edges([edge for a, b in pairs for edge in ((a, b), (b, a))])

    def test_route_spans_more_than_three_degrees(self):
        self.users(*"abcdefg")
        self.mutual(*zip("abcdef", "bcdefg"))
        routes = self.db.routes("a", "g")
        self.assertEqual(routes[0]["hops"], 6)
        self.assertEqual([step["pk"] for step in routes[0]["steps"]], list("abcdefg"))
        self.assertEqual(routes[0]["cost"], 6)

    def test_weighted_route_and_mutual_filter(self):
        self.users(*"abcdefg")
        self.mutual(("a", "b"), ("b", "c"), ("c", "d"), ("d", "g"))
        self.db.add_edges([("a", "e"), ("e", "f"), ("f", "g")])
        routes = self.db.routes("a", "g")
        self.assertEqual([step["pk"] for step in routes[0]["steps"]], list("abcdg"))
        self.assertEqual(routes[0]["cost"], 4)
        self.assertEqual([step["pk"] for step in routes[1]["steps"]], list("aefg"))
        self.assertEqual(routes[1]["cost"], 4.5)
        self.assertEqual(self.db.routes("a", "g", mutual_only=True)[0]["hops"], 4)
        self.assertEqual(self.db.routes("a", "g", mutual_only=True, k=2)[0]["mutual_hops"], 4)

    def test_frontier_reaches_uncrawled_people_beyond_two_hops(self):
        self.users(*"abcdef")
        self.mutual(*zip("abcde", "bcdef"))
        for pk in "abcde":
            self.db.mark(pk, "done")
        self.assertEqual(self.db.frontier(["a"], per_side=2), ["f"])


if __name__ == "__main__":
    unittest.main()
