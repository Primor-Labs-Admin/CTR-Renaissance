#!/usr/bin/env python3
# Folha de contato das 8 capturas de uma volta: tools/folha.py <pasta> [<pasta2> ...] (2+ pastas = lado a lado)
import sys, cv2, numpy as np
ds = sys.argv[1:]
cap = [1, 2, 3, 4, 5, 6, 7, 0] if len(ds) == 1 else [1, 2, 4, 5]
rows = []
for k in range(0, len(cap), 2):
    rows.append(np.hstack([cv2.resize(cv2.imread("%s/c%d.png" % (d, i)), (800, 450) if len(ds) == 1 else (480, 270), interpolation=cv2.INTER_AREA) for i in cap[k:k + 2] for d in ds]))
cv2.imwrite(ds[-1] + "/sel.png", np.vstack(rows))
