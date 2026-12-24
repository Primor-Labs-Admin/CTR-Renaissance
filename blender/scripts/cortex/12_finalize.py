"""Último passo: cria assets_hd/cortex/runtime/READY somente se a validação passou."""
import sys, os, json, hashlib
sys.path.insert(0, os.path.dirname(__file__))
from cortexlib import RUNTIME, WORK
rep = json.load(open(os.path.join(WORK, 'validation_report.json')))
ready = os.path.join(RUNTIME, 'READY')
if os.path.exists(ready):
    os.remove(ready)
if rep.get('ok'):
    open(ready, 'w').close()
    print('FINAL READY criado')
else:
    print('FINAL validação com erros, READY não criado:', rep.get('errors'))
