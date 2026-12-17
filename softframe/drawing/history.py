"""Bounded undo/redo history for document edits using immutable JSON snapshots."""
from __future__ import annotations
import copy, json
from .document import DrawingDocument

class DocumentHistory:
    def __init__(self,document:DrawingDocument,limit:int=100):
        if limit<1: raise ValueError("history limit must be positive")
        self.document=document; self.limit=limit
        self._states=[self._snapshot()]; self._index=0
    def _snapshot(self)->str: return json.dumps(self.document.to_dict(),sort_keys=True,separators=(",",":"))
    @property
    def can_undo(self)->bool: return self._index>0
    @property
    def can_redo(self)->bool: return self._index<len(self._states)-1
    def checkpoint(self)->None:
        state=self._snapshot()
        if state==self._states[self._index]: return
        self._states=self._states[:self._index+1]; self._states.append(state)
        if len(self._states)>self.limit+1: self._states.pop(0)
        self._index=len(self._states)-1
    def _restore(self,index:int)->DrawingDocument:
        restored=DrawingDocument.from_dict(json.loads(self._states[index]))
        self.document.width=restored.width; self.document.height=restored.height
        self.document.name=restored.name; self.document.color_space=restored.color_space
        self.document.layers=restored.layers; self.document.version=restored.version
        self._index=index; return self.document
    def undo(self)->DrawingDocument:
        if not self.can_undo: return self.document
        return self._restore(self._index-1)
    def redo(self)->DrawingDocument:
        if not self.can_redo: return self.document
        return self._restore(self._index+1)
