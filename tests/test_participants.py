from pathlib import Path
import tempfile
import unittest
from kestrel_drop.manager import Library
from kestrel_drop.participants import review,export_review
import csv

class ParticipantReviewTests(unittest.TestCase):
    def test_replacement_and_reassignment_preserve_past_people_without_claiming_wear_times(self):
        with tempfile.TemporaryDirectory() as tmp:
            library=Library(tmp);store=library._writable_store()
            for serial in ('1','2','3'):store.register_device(serial,'D2')
            store.update_metadata([('1',{'management_code':'D2-001','participant_code':'P1'}),('2',{'management_code':'D2-002','participant_code':'P1'})])
            store.update_metadata([('1',{'participant_code':'P2'})])
            before=library.database_path.read_bytes();result=review(store)
            self.assertEqual(library.database_path.read_bytes(),before)
            people={p['participant_code']:p for p in result['participants']}
            self.assertEqual(people['P1']['current_devices'],1);self.assertEqual(people['P1']['historical_devices'],1)
            self.assertTrue(people['P1']['review_required']);self.assertTrue(people['P2']['review_required'])
            links=[r for r in result['device_links'] if r['serial']=='1'];self.assertEqual(len(links),2)
            self.assertTrue(all(r['assignment_status']=='领用时段未确认' for r in links))
            self.assertTrue(all('交接时间' in row['meaning'] for row in result['metadata_changes']))

    def test_export_is_complete_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            l=Library(tmp);s=l._writable_store();s.register_device('123','D2');s.update_metadata([('123',{'participant_code':'01-X'})])
            result=review(s);path=Path(tmp)/'review.csv';export_review(result,path)
            with path.open(encoding='utf-8-sig',newline='') as f:rows=list(csv.reader(f))
            self.assertEqual(rows[1][0],'01-X');self.assertEqual(len(rows),2)
            with self.assertRaises(FileExistsError):export_review(result,path)
