"""Escenario de laboratorio: planos, manifiestos y páginas expresados por separado."""
from datetime import timedelta

from capture_contract import (Capture, DESTINATION, ExpectedRead, Manifest, ORIGIN,
                         Page, RECORD_FIELDS, SOURCE_FIELDS, Scope)
from domain import Policy
from readers import FakeExecutionSource, FakeRegisterDestination


SCOPE = Scope("fuente-ficticia","trabajo-ficticio")
ORIGIN_PLAN = ExpectedRead("origen-ficticio",ORIGIN,"fixture/origen",SCOPE)
DESTINATION_PLAN = ExpectedRead("destino-ficticio",DESTINATION,"fixture/destino",SCOPE)
DESTINATION_REVISION = "revision-destino-ficticia-1"
POLICY = Policy(timedelta(0),timedelta(0))

SUCCESS = (SCOPE.source,"copia-01",SCOPE.job,"2038-02-21T00:00:05Z",
           "succeeded","complete","2038-02-20T23:59:30Z","2038-02-21T00:00:00Z",0,"eventos")
TARGET = ("registro-01",SCOPE.source,SCOPE.job,"2038-02-20T23:58:00Z",
          "2038-02-21T00:00:00Z",None,None,None)


def example():
    a = Manifest("origen-ficticio",ORIGIN,"fixture/origen",SCOPE,"marcador-origen-1",1,(1,))
    b = Manifest("destino-ficticio",DESTINATION,"fixture/destino",SCOPE,DESTINATION_REVISION,1,(1,))
    return (FakeExecutionSource(Capture(True,a,a,(Page(0,a.marker,SOURCE_FIELDS,(SUCCESS,)),),True)),
            FakeRegisterDestination(Capture(True,b,b,(Page(0,b.marker,RECORD_FIELDS,(TARGET,)),),True)))
