"""Rumor tier ranks by MATERIALITY (contributor score blended with attention),
not attention alone — so a top-contributor's zero-buzz departure (the daya-guo
case) outranks a loud but low-contributor lead."""

from __future__ import annotations

from frontier_intel.delivery.build import _move_items
from frontier_intel.storage import connect


def _seed(tmp_path):
    conn = connect(tmp_path / "m.sqlite")
    # alice = a heavy contributor; bob = no track record
    conn.execute("INSERT INTO entities (id,kind,canonical_name,origin,first_seen) VALUES "
                 "(1,'person','alice lead','seed','t'), (2,'person','bob noname','seed','t')")
    conn.execute(
        "INSERT INTO contributor_signals (entity_id, lab_key, n_lab_works, n_reports, "
        "report_credit, position_credit, n_repos_owned, adoption_credit, updated_at) VALUES "
        "(1,'deepseek',30,3,5.0,15.0,4,1.0,'t'), (2,'openai',0,0,0.0,0.0,0,0.0,'t')"
    )
    # alice: bare departure, ZERO crowd-attention (a Brave/web lead)
    # bob: a loud lead with high attention
    conn.execute(
        "INSERT INTO move_leads (source, person, from_org, to_org, status, attention, "
        "first_seen, last_seen, evidence_url) VALUES "
        "('brave_search','alice lead','deepseek','departed','unverified',0,'t','t','http://a'),"
        "('hn_chatter','bob noname','openai','anthropic','unverified',999,'t','t','http://b')"
    )
    conn.commit()
    return conn


def test_high_contributor_zero_attention_outranks_loud_low_contributor(tmp_path):
    conn = _seed(tmp_path)
    items = _move_items(conn, labs_by_key={})
    rumors = [m for m in items if m.status == "rumor"]
    assert [m.person for m in rumors][0] == "alice lead"  # materiality, not attention
    alice = next(m for m in rumors if m.person == "alice lead")
    bob = next(m for m in rumors if m.person == "bob noname")
    assert alice.subject_score > bob.subject_score  # the who-matters weight is attached
    assert alice.attention == 0 and bob.attention == 999  # despite the attention gap


def test_one_card_per_person_competing_destinations_collapse(tmp_path):
    conn = connect(tmp_path / "d.sqlite")
    conn.execute("INSERT INTO entities (id,kind,canonical_name,origin,first_seen) VALUES "
                 "(1,'person','ilya sutskever','seed','t')")
    conn.execute("INSERT INTO contributor_signals (entity_id, lab_key, n_lab_works, "
                 "position_credit, updated_at) VALUES (1,'openai',20,10.0,'t')")
    # three competing candidate destinations for ONE person (as move_leads dedups
    # on (source,person,to_org), these are distinct rows)
    conn.execute(
        "INSERT INTO move_leads (source, person, to_org, status, attention, first_seen, "
        "last_seen, evidence_url) VALUES "
        "('hn_chatter','ilya sutskever','new_venture','unverified',11,'t','t','http://1'),"
        "('google_news','ilya sutskever','ssi','unverified',2,'t','t','http://2'),"
        "('google_news','ilya sutskever','openai','unverified',3,'t','t','http://3')"
    )
    conn.commit()
    rumors = [m for m in _move_items(conn, labs_by_key={}) if m.status == "rumor"]
    assert len(rumors) == 1  # collapsed to ONE card, not three
    assert rumors[0].person == "ilya sutskever"
    assert len(rumors[0].alt_destinations) == 2  # the two non-representative destinations
