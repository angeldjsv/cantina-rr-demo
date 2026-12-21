"""CSV privado solicitado por el operador; no requiere Qt ni una conexión."""
import csv
from pathlib import Path


def export_csv(path,headers,rows):
    def safe(value):
        if value is None:return ''
        if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')):
            return "'"+value
        return value
    with Path(path).open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(headers)
        writer.writerows(tuple(safe(value) for value in row) for row in rows)
