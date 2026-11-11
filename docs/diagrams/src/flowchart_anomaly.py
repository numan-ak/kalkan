"""Flowchart — anomaly detection on the audit stream.

Run:  python docs/diagrams/src/flowchart_anomaly.py
"""

from umlkit import Diagram

d = Diagram(1180, 1420)
X, L, R = 520, 290, 750

start = d.terminal(X, 50, "Yeni denetim kaydı")
window = d.step(X, 150, "Ajanın kayan penceresine ekle\n(son N olay)", w=320)
features = d.step(X, 265, "Öznitelik çıkar: çağrı sıklığı, araç dağılımı,\nsaat, kayıt sayısı, red oranı", w=440)
trained = d.decision(X, 390, "Model\neğitildi mi?")
collect = d.step(950, 390, "Olayı eğitim\nverisine ekle", w=220)
iforest = d.step(L, 520, "Isolation Forest\nanomali skoru", w=260, style="accent")
lstm = d.step(R, 520, "LSTM: sıradaki olayın\nolasılığı", w=260, style="accent")
combine = d.step(X, 630, "Skorları birleştir\n(0 = normal, 1 = anormal)", w=320)
over = d.decision(X, 755, "Skor ≥ eşik?")
alert = d.step(X, 885, "Uyarı kaydı oluştur (alerts)", w=320, style="warn")
high = d.decision(X, 1005, "Yüksek risk mi?")
suspend = d.step(950, 1005, "Ajanı askıya al", w=220, style="warn")
notify = d.step(X, 1135, "Yöneticiye panelde bildir", w=320)
end = d.terminal(X, 1260, "Bitir")
normal = d.terminal(110, 755, "Normal", w=140)

d.flow(start, window)
d.flow(window, features)
d.flow(features, trained)
d.flow(trained, collect, "Hayır")
d.flow(collect, end, via=[(1125, 390), (1125, 1260)])
d.flow(trained, iforest, "Evet", via=[(X, 455), (L, 455)], at=0.2)
d.flow((X, 455), lstm, via=[(R, 455)])
d.back.append('<circle cx="520" cy="455" r="4.5" fill="#4A63B5"/>')
d.flow(iforest, combine, via=[(L, 630)])
d.flow(lstm, combine, via=[(R, 630)])
d.flow(combine, over)
d.flow(over, normal, "Hayır")
d.flow(over, alert, "Evet", offset=(26, 0))
d.flow(alert, high)
d.flow(high, suspend, "Evet")
d.flow(high, notify, "Hayır", offset=(28, 0))
d.flow(suspend, notify, via=[(950, 1135)])
d.flow(notify, end)

d.note(40, 1335, 1100, "Modeller yalnızca normal kabul edilen geçmiş kayıtlarla eğitilir ve belirli aralıklarla yeniden "
       "eğitilir.\nEşik ve \"yüksek risk\" sınırı panelden ayarlanır; yanlış alarmlar yönetici geri bildirimiyle işaretlenir.")
d.save("flowchart_anomaly")
