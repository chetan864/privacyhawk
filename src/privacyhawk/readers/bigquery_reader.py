"""Google BigQuery. bigquery://project/dataset (or bigquery://project for every dataset).
Reads rows with the free table-read API, not queries, so a scan costs no query bytes.
Credentials: Google application default credentials.   (pip install privacyhawk[bigquery])"""
from ..model import Table
from ._util import Url, scheme_of


class BigQueryReader:
    name = "bigquery"
    priority = 10

    def can_open(self, target):
        return scheme_of(target) == "bigquery"

    def open(self, target, open_any=None):
        try:
            from google.cloud import bigquery
        except ImportError as e:
            raise RuntimeError("this reader needs google-cloud-bigquery: pip install privacyhawk[bigquery]") from e
        url = Url(target)
        client = bigquery.Client(project=url.host)
        datasets = [url.path] if url.path else [d.dataset_id for d in client.list_datasets()]
        tables = []
        for ds in datasets:
            for t in client.list_tables(f"{url.host}.{ds}"):
                full = client.get_table(t.reference)
                cols = [f.name for f in full.schema]

                def rows(limit, ref=full):
                    for r in client.list_rows(ref, max_results=limit):
                        yield tuple("" if v is None else v for v in r.values())

                tables.append(Table(f"bigquery://{url.host}", f"{ds}.{t.table_id}", cols, rows))
        return tables
