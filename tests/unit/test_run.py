from firstpr.ingestion import run

class FakeConn:
    def __enter__(self):
        return self
    def __exit__(self,*a):
        return False
    def commit(self):
        pass

def setup(monkeypatch):
    monkeypatch.setattr(run,"get_conn",lambda:FakeConn())
    monkeypatch.setattr(run,"slice_queries",lambda b,s,e,newest_first=False: iter([("q1",100),("q2",100)]))
    monkeypatch.setattr(run,"iter_pages",lambda q: iter([[{"id":1},{"id":2}],[{"id":3}, {"id":4}]]))
    monkeypatch.setattr(run,"store_issue",lambda conn, node, t:None)

def test_per_slice_cap(monkeypatch):
    setup(monkeypatch)
    assert run.crawl("x",None,None,per_slice=2)==4

def test_no_cap(monkeypatch):
    setup(monkeypatch)
    assert run.crawl("x",None,None)==8


