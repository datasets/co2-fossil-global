import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('update', Path(__file__).parents[1] / 'scripts/update.py')
update = importlib.util.module_from_spec(spec)
spec.loader.exec_module(update)

class ReleaseTests(unittest.TestCase):
    def test_release_follows_stable_concept_record(self):
        self.assertTrue(hasattr(update, 'resolve_release'), 'Refresh must resolve the latest primary release rather than keep using 2025')
        record = {'conceptrecid': '5569234', 'id': 23667912, 'doi': '10.5281/zenodo.23667912', 'metadata': {'version': '2026v11', 'publication_date':'2026-10-26', 'license': {'id': 'cc-by-4.0'}}, 'files':[{'key':'GCB2026v11_MtCO2_flat.csv','checksum':'md5:74b3acab5e94ab4513c0c1236b86286e','links':{'self':'https://zenodo.org/api/records/23667912/files/GCB2026v11_MtCO2_flat.csv/content'}}]}
        release = update.resolve_release(record)
        self.assertEqual(release['version'], '2026v11')
        self.assertEqual(release['doi'], '10.5281/zenodo.23667912')


class ParserTests(unittest.TestCase):
    header = 'Country,ISO 3166-1 alpha-3,UN M49,Year,Total,Coal,Oil,Gas,Cement,Flaring,Other,Per Capita\n'
    row = 'Global,WLD,900,1750,9.3,9.3,,,,,,0.01\n'

    def test_primary_units_and_fuels_are_preserved(self):
        rows = update.parse_global_rows(self.header + self.row)
        self.assertEqual(rows[0]['Total_MtCO2'], 9.3)
        self.assertEqual(rows[0]['Coal_MtCO2'], 9.3)
        self.assertIsNone(rows[0]['Gas_MtCO2'])
        self.assertEqual(rows[0]['PerCapita_tCO2'], 0.01)

    def test_error_page_is_not_data(self):
        with self.assertRaises(ValueError):
            update.parse_global_rows('<html>Access denied</html>')

    def test_duplicate_global_year_fails(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            update.parse_global_rows(self.header + self.row + self.row)

    def test_nonfinite_or_missing_total_fails(self):
        for total in ['NaN', 'inf', '', '-1']:
            with self.subTest(total=total), self.assertRaises(ValueError):
                update.parse_global_rows(self.header + self.row.replace(',9.3,9.3,', ',' + total + ',9.3,'))

    def test_missing_historical_year_fails(self):
        with self.assertRaisesRegex(ValueError, 'complete annual history'):
            update.parse_global_rows(self.header + self.row + self.row.replace('1750', '1752'))

    def test_download_checksum_fails_closed(self):
        with self.assertRaisesRegex(ValueError, 'checksum'):
            update.verify_download(b'<html>Access denied</html>', {'checksum':'md5:'+'0'*32})

if __name__ == '__main__':
    unittest.main()
