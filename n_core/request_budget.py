"""Capacidad compartida: dos consultas, una de mantenimiento y prioridad al usuario."""
import threading
from contextlib import contextmanager
from n_core.router import Cancelled

class RequestBudget:
 def __init__(self):self.condition=threading.Condition();self.active=0;self.background=0;self.waiting=0;self.peak=0
 @contextmanager
 def slot(self,low_priority,cancel):
  with self.condition:
   if not low_priority:self.waiting+=1
   try:
    while self.active>=2 or low_priority and (self.background>=1 or self.waiting):
     if cancel.is_set():raise Cancelled('Consulta detenida antes de obtener capacidad.')
     self.condition.wait(.1)
    if cancel.is_set():raise Cancelled('Consulta detenida antes de enviarse.')
    self.active+=1;self.background+=int(low_priority);self.peak=max(self.peak,self.active)
   finally:
    if not low_priority:self.waiting-=1
    self.condition.notify_all()
  try:yield
  finally:
   with self.condition:self.active-=1;self.background-=int(low_priority);self.condition.notify_all()
