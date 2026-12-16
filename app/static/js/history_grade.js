// Літерна шкала — та сама, що на сервері (app/core/scoring.py).
export const scoring = s => (s >= 100 ? 'A+' : s >= 90 ? 'A' : s >= 80 ? 'B' : s >= 70 ? 'C' : s >= 60 ? 'D' : 'F');
