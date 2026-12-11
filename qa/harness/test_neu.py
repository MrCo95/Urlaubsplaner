#!/usr/bin/env python3
"""Tests für Steuerzentrale und Deep Dive (v2). Start: python3 qa/harness/make_page.py && python3 qa/harness/test_neu.py"""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from playwright.sync_api import sync_playwright
import test_app as T

FAIL = []
def ok(i, c, m):
    print(('PASS ' if c else 'FAIL ') + i + ' ' + m)
    if not c: FAIL.append(i)

def main():
    seed = dict(T.TRAV)
    seed['trips/ta'] = T.trip_doc('[TEST] Asien', 'Recherche', ziel={'modus': 'konkret', 'text': 'Thailand'}, zeitraum={'fruehester_start': '2099-02-01', 'spaetester_rueckflug': '2099-02-15', 'dauer_min': 12, 'dauer_max': 14, 'flex_tage': 0})
    seed['trips/tb'] = T.trip_doc('[TEST] Rom', 'Idee')
    seed['vorschlaege/v1'] = {'trip': 'ta', 'titel': 'Vorschlag eins', 'effekt': 'spart 100 €', 'status': 'offen', 'stand': '2026-12-01'}
    seed['auftraege/a1'] = {'trip': 'ta', 'art': 'deepdive', 'status': 'offen', 'datum': '2026-12-01T10:00:00Z', 'text': ''}
    seed['plans/ta'] = {'tage': [{'eintraege': [{'id': 'e1', 'zeit': '10:00', 'titel': 'Flug <b>x</b>', 'kategorie': 'Anreise', 'status': 'offen'}]}, {'eintraege': []}], 'packliste': [], 'dokumente': [], 'hinweise': []}
    seed['deepdive/ta'] = {'stand': '2026-12-11',
      'gesundheit': {'einreise': [{'titel': 'Reisepass <i>', 'text': 'Kinder brauchen eigenen Pass', 'quelle': 'Auswärtiges Amt', 'unsicher': True}], 'impfungen': [{'name': 'Hepatitis A', 'status': 'Empfohlen', 'text': 'Vor Reise klären', 'quelle': 'RKI'}], 'kind_hinweise': ['Kinderarzt fragen']},
      'alternativen': [{'ziel': 'Penang', 'reisezeit': 'Feb', 'preisrahmen': '1.090 €', 'pro': ['ruhig'], 'contra': ['weit'], 'fit': 'hoch'}],
      'aktivitaeten': [{'titel': 'Elefantenschutz', 'ort': 'Chiang Mai', 'kategorie': 'Tiere', 'alter': 'ab 4', 'dauer': '4 Std.', 'kosten': '60 €'}, {'titel': 'Strand', 'ort': 'Krabi', 'kategorie': 'Strand'}],
      'fristen': [{'datum': '2099-01-01', 'titel': 'Pass beantragen', 'text': 'Kinderreisepass'}], 'transfers': [{'titel': 'DUS–BKK', 'strecke': 'Flug', 'dauer': '11 h'}]}
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=(glob.glob('/opt/pw-browsers/chromium-*/chrome-linux*/chrome') or [None])[0], args=['--no-sandbox'])
        ctx, pg = T.new_page(b, seed=seed, zentrale=True)
        pg.wait_for_selector('#z-kpi .kpi')
        kp = pg.inner_text('#z-kpi')
        ok('Z-1', pg.eval_on_selector('[data-act=nav][aria-current=page]', 'e=>e.dataset.v') == 'zentrale', 'Start in der Zentrale')
        ok('Z-2', '2' in pg.inner_text('#z-kpi .kpi:nth-child(1) b') and 'Offene Vorschläge' in kp, 'Kennzahlen: 2 Reisen, Vorschläge')
        ok('Z-3', 'Vorschlag eins' in pg.inner_text('#z-todo') and 'Pass beantragen' in pg.inner_text('#z-todo'), 'Nächste Schritte zeigen Vorschlag und Frist')
        ok('Z-4', 'Deep Dive' in pg.inner_text('#z-jobs'), 'Offener Auftrag sichtbar')
        pg.screenshot(path=os.path.join(T.SHOTS, '20-zentrale-desktop.png'))
        pg.click('#z-trips [data-act=open][data-id=ta]'); pg.wait_for_selector('#dtabs')
        pg.click('[data-act=tab][data-v=deepdive]'); pg.wait_for_selector('#dd-body .dd')
        ok('D-1', 'Hepatitis A' in pg.inner_text('#dd-body') and 'Reisepass' in pg.inner_text('#dd-body') and 'keine medizinische beratung' in pg.inner_text('#dd-body').lower(), 'Gesundheit: Einreise, Hinweis „keine medizinische Beratung“')
        ok('D-2', pg.query_selector('#dd-body .dd b, #dd-body .dd i') is None, 'HTML in Daten wird maskiert')
        ok('D-3', 'unsicher' in pg.inner_text('#dd-body') and 'Kinderarzt' in pg.inner_text('#dd-body'), 'Unsicher-Markierung und Kinderhinweis')
        pg.screenshot(path=os.path.join(T.SHOTS, '21-deepdive-gesundheit.png'))
        pg.click('[data-act=dtab][data-v=gesundheit]'); pg.wait_for_timeout(100)
        for v, probe in [('alternativen', 'Penang'), ('aktivitaeten', 'Elefantenschutz'), ('wann', 'Pass beantragen')]:
            pg.click(f'[data-act=dtab][data-v={v}]'); pg.wait_for_timeout(150)
            ok('D-' + v, probe in pg.inner_text('#dd-body'), f'Tab {v} zeigt Inhalt')
        ok('D-4', 'DUS–BKK' in pg.inner_text('#dd-body') and 'Flug <b>x</b>' in pg.inner_text('#dd-body'), 'Wann/Wo/Wie: Transfer und Plan-Zeitstrahl, Text maskiert')
        pg.click('[data-act=dtab][data-v=aktivitaeten]'); pg.click('.dd.tap:has-text("Elefantenschutz")'); pg.wait_for_selector('dialog[open] .dlg-b')
        ok('T-1', 'ab 4' in pg.inner_text('dialog') and '60 €' in pg.inner_text('dialog'), 'Kachel öffnet Detailebene mit allen Feldern')
        pg.click('dialog [data-act=ddbacklog]'); pg.wait_for_timeout(300)
        ok('T-2', any(v.get('titel') == 'Elefantenschutz' for k, v in pg.evaluate('window.__db._dump()').items() if k.startswith('backlog/')), 'Detail: „In den Backlog“ legt Eintrag an')
        pg.keyboard.press('Escape')
        pg.click('[data-act=nav][data-v=zentrale]'); pg.wait_for_selector('#z-kpi'); pg.click('#z-kpi .kpi:nth-child(2)'); pg.wait_for_selector('#u-main')
        ok('T-3', 'Vorschlag eins' in pg.inner_text('#u-opt'), 'Kennzahl „Vorschläge“ führt zur Reise mit dem Vorschlag')
        pg.click('[data-act=tab][data-v=deepdive]'); pg.click('[data-act=dtab][data-v=aktivitaeten]'); pg.click('[data-act=ddkat][data-v=Strand]'); pg.wait_for_timeout(150)
        ok('D-5', 'Elefantenschutz' not in pg.inner_text('#dd-body') and 'Strand' in pg.inner_text('#dd-body'), 'Aktivitäten lassen sich nach Kategorie filtern')
        pg.click('[data-act=nav][data-v=reisen]'); pg.wait_for_selector('#grid .card'); pg.click('.card:has([data-id=tb]) .open-card'); pg.click('[data-act=tab][data-v=deepdive]'); pg.wait_for_selector('#dd-body .empty')
        pg.click('[data-act=ddsuche]'); pg.wait_for_timeout(300)
        db = pg.evaluate('window.__db._dump()')
        ok('D-6', any(v.get('art') == 'deepdive' and v.get('trip') == 'tb' for k, v in db.items() if k.startswith('auftraege/')), 'Leerzustand: „Deep Dive anfragen“ legt Auftrag an')
        ok('D-7', any('deepdive' in s for s in (pg.evaluate('window.__sent || []') and [json.dumps(x) for x in pg.evaluate('window.__sent')]) or []), 'Claude-Sitzung wird geweckt')
        ctx.close()
        ctx, pg = T.new_page(b, w=390, h=800, seed=seed, zentrale=True)
        pg.wait_for_selector('#z-kpi .kpi')
        ok('M-1', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), 'Handy: Zentrale ohne horizontales Scrollen')
        pg.screenshot(path=os.path.join(T.SHOTS, '22-zentrale-handy.png'))
        pg.click('#z-trips [data-act=open][data-id=ta]'); pg.wait_for_selector('#dtabs'); pg.click('[data-act=tab][data-v=deepdive]'); pg.click('[data-act=dtab][data-v=wann]'); pg.wait_for_timeout(200)
        ok('M-2', pg.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1'), 'Handy: Deep Dive ohne horizontales Scrollen')
        ctx.close()
        ctx, pg = T.new_page(b, scheme='dark', seed=seed, zentrale=True); pg.wait_for_selector('#z-kpi .kpi')
        ok('M-3', pg.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(0, 0, 0)', 'Dunkelmodus folgt dem System')
        pg.screenshot(path=os.path.join(T.SHOTS, '23-zentrale-dunkel.png'))
        ok('E-1', not T.ERRS, 'Keine JavaScript-Fehler: %s' % T.ERRS[:2])
        b.close()
    print('Neu: %d fehlgeschlagen' % len(FAIL)); sys.exit(1 if FAIL else 0)
main()
