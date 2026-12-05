"""Verify review coverage, event timing, and the world-table import."""

import csv
from collections import Counter
from datetime import date

import duckdb

from generator.build_reviews import HERE, build


def test_reviews_match_source_events_and_world_schema(tmp_path):
    sources = {
        'stock/syn_stock_daily.csv': 'store_id,date,category,out_of_stock\nS02,2026-05-19,C,true\nS02,2026-07-18,D,true\n',
        'competitors/syn_competitors.csv': 'competitor_id,name,lat,lon,opening_date,category\nC05,Rival E,3.1260335,101.7411578,2026-05-02,General fashion\n',
        'online/syn_delivery_cells.csv': 'cell_id,lat,lon\nKV-1,3.129,101.728\n',
        'online/syn_online_daily.csv': 'cell_id,date,orders,value_rm\nKV-1,2026-09-09,3,405.00\n',
    }
    for name, text in sources.items():
        source = tmp_path / name
        source.parent.mkdir(exist_ok=True)
        source.write_text(text, encoding='utf-8')

    output = tmp_path / 'syn_reviews.csv'
    repeated = tmp_path / 'repeated.csv'
    build(tmp_path, seed=1, output=output)
    build(tmp_path, seed=1, output=repeated)
    assert output.read_bytes() == repeated.read_bytes()
    with output.open(newline='', encoding='utf-8') as file:
        rows = list(csv.DictReader(file))
    with (HERE / 'syn_stores.csv').open(newline='', encoding='utf-8') as file:
        openings = {row['store_id']: row['opened'] for row in csv.DictReader(file)}
    assert Counter(row['store_id'] for row in rows) == dict.fromkeys(openings, 20)
    assert Counter(row['language'] for row in rows) == {'en': 480, 'ms': 120}
    assert all(max(openings[row['store_id']], '2024-01-01') <= row['review_date'] <= '2026-11-01' for row in rows)

    stock = [row for row in rows if row['store_id'] == 'S02' and ('empty shelves' in row['text'] or 'habis stok' in row['text'])]
    assert {row['review_date'] for row in stock} == {'2026-05-19', '2026-07-18'}
    rival = [row for row in rows if row['store_id'] == 'S03' and 'Rival E' in row['text']]
    assert rival and all(row['review_date'] >= '2026-05-02' for row in rival)
    parking = [
        row for row in rows if row['store_id'] == 'S09'
        and any(word in row['text'].casefold() for word in ('parking', 'tempat letak kereta'))
    ]
    assert {date.fromisoformat(row['review_date']).isocalendar().week for row in parking} == set(range(22, 27))
    assert len({row['text'] for row in parking}) == len(parking) == 5
    assert any(row['store_id'] == 'S03' and row['review_date'] == '2026-09-09' and '9.9' in row['text'] for row in rows)

    with duckdb.connect() as db:
        db.execute((HERE / 'schema/world.sql').read_text())
        db.execute('INSERT INTO syn_reviews SELECT * FROM read_csv(?)', [str(output)])
        assert db.sql('SELECT count(*) FROM syn_reviews').fetchall() == [(600,)]
