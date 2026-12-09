from dataclasses import replace
from datetime import datetime
import pickle
import unittest
from unittest.mock import patch

from acquisition import analyze
from capture_contract import Scope
from domain import Expected, Metric, Observation, Quality, State
from acquisition_fixtures import (
    DESTINATION_PLAN, DESTINATION_REVISION, ORIGIN_PLAN, POLICY, SUCCESS, TARGET, example, reference,
)
from registration_plan import Binding, Snapshot
from review import Case, FindingKind, review


class FailingReader:
    def read(self):
        raise OSError("detalle no público del lector")


class AcquisitionTest(unittest.TestCase):
    def setUp(self):
        self.origin,self.dest = example()

    def run_capture(self, origin=None, dest=None, revision=DESTINATION_REVISION, proof=reference()):
        return analyze(self.origin if origin is None else origin,
                       self.dest if dest is None else dest,
                       ORIGIN_PLAN,DESTINATION_PLAN,revision,POLICY,closure=proof)

    def rejected(self, reason, **kw):
        # Oráculo independiente: una adquisición rechazada ni llama al componente posterior.
        readers=(kw.get("origin",self.origin),kw.get("dest",self.dest))
        before=pickle.dumps(readers)
        with patch("acquisition.review",side_effect=AssertionError("DP-005 no debe ejecutarse")) as audit:
            res=self.run_capture(**kw)
            audit.assert_not_called()
        self.assertEqual(pickle.dumps(readers),before)
        self.assertEqual(res.status,"adquisicion-retenida")
        self.assertTrue(res.needs_human)
        self.assertIsNone(res.report)
        self.assertIn(reason,res.diagnostics[0])
        return res

    def change_page(self, reader, **kw):
        c=reader.snapshot
        return replace(reader,snapshot=replace(c,pages=(replace(c.pages[0],**kw),)))

    def with_rows(self, reader, rows, split=True):
        c=reader.snapshot
        sizes=tuple(1 for _ in rows) if split else (len(rows),)
        m=replace(c.before,total=len(rows),page_sizes=sizes)
        p=c.pages[0]
        pages=tuple(replace(p,number=i,rows=(r,)) for i,r in enumerate(rows)) if split else (
            replace(p,rows=tuple(rows)),)
        return replace(reader,snapshot=replace(c,before=m,after=m,pages=pages))

    def test_exact_dp005_oracle_and_inputs_unchanged(self):
        before=pickle.dumps((self.origin,self.dest))
        res=self.run_capture()
        # Independiente de la transformación: se construyen directamente tipos DP-004/005.
        dt=datetime.fromisoformat
        o=Observation("fuente-ficticia","copia-01","trabajo-ficticio",dt("2038-02-21T00:00:05+00:00"),
                      State.SUCCEEDED,Quality.COMPLETE,dt("2038-02-20T23:59:30+00:00"),
                      dt("2038-02-21T00:00:00+00:00"),(Metric("errores","eventos",0),))
        e=Expected("registro-01","fuente-ficticia","trabajo-ficticio",dt("2038-02-20T23:58:00+00:00"),
                   dt("2038-02-21T00:00:00+00:00"))
        report=review(Case(1,(o,),(e,),POLICY,Snapshot(DESTINATION_REVISION,()),DESTINATION_REVISION))
        self.assertEqual(res.report,report)
        self.assertEqual(res.report.findings[0].kind,FindingKind.PROPOSE_SUCCESS)
        self.assertEqual(res.source_evidence.expected_identity,"origen-ficticio")
        self.assertEqual(res.source_evidence.observed_identity,"origen-ficticio")
        self.assertEqual(res.source_evidence.provenance,"fixture/origen")
        self.assertEqual(res.destination_evidence.page_sizes,(1,))
        self.assertEqual(res.destination_evidence.marker_before,DESTINATION_REVISION)
        self.assertEqual(pickle.dumps((self.origin,self.dest)),before)

    def test_capture_and_dry_run_open_no_file_or_network_or_process(self):
        def forbidden(*args, **kwargs):
            raise AssertionError("efecto fuera del banco")
        with (patch("builtins.open",side_effect=forbidden),
              patch("io.open",side_effect=forbidden),
              patch("socket.socket",side_effect=forbidden),
              patch("subprocess.Popen",side_effect=forbidden)):
            result=self.run_capture()
            self.assertEqual(result.status,"revision-en-seco")
            self.assertEqual(result.report.findings[0].kind,FindingKind.PROPOSE_SUCCESS)

    def test_empty_covered_is_not_absent(self):
        res=self.run_capture(origin=self.with_rows(self.origin,()),proof=reference(origin_rows=()))
        self.assertEqual(res.status,"revision-en-seco")
        self.assertEqual(res.source_evidence.total_rows,0)
        self.assertFalse(res.report.findings)
        self.assertEqual(res.report.coverage[0].status,"no-observado")
        res=self.run_capture(dest=self.with_rows(self.dest,()),proof=reference(destination_rows=()))
        self.assertEqual(res.report.findings[0].kind,FindingKind.NO_CANDIDATE)
        for k,r in (("origin",self.origin),("dest",self.dest)):
            self.rejected("captura-ausente",**{k:replace(r,snapshot=None)})
            self.rejected("captura-inaccesible",**{k:replace(r,snapshot=replace(r.snapshot,accessible=False))})
            self.rejected("captura-declarada-incompleta",**{k:replace(r,snapshot=replace(
                r.snapshot,claims_complete=False))})
            self.rejected("paginacion-incompleta",**{k:replace(r,snapshot=replace(r.snapshot,pages=()))})

    def test_no_empty_without_manifest_even_with_flag(self):
        for k,r in (("origin",self.origin),("dest",self.dest)):
            empty=self.with_rows(r,())
            self.rejected("manifiesto-ausente",**{k:replace(empty,snapshot=replace(empty.snapshot,after=None))})

    def test_omitted_page_cannot_be_replaced_by_exact_copy(self):
        r=self.with_rows(self.origin,(SUCCESS,SUCCESS))
        first=r.snapshot.pages[0]
        self.rejected("paginacion-incompleta",origin=replace(r,snapshot=replace(r.snapshot,pages=(first,first))))

    def test_reader_failure_does_not_fabricate_empty_capture(self):
        res=self.rejected("captura-inaccesible",dest=FailingReader())
        self.assertNotIn("detalle",res.diagnostics[0])

    def test_bad_number_count_and_stale_page(self):
        for kw,reason in (
            ({"number":1},"pagina-fuera-de-cobertura"),
            ({"number":True},"pagina-fuera-de-cobertura"),
            ({"rows":()},"pagina-con-total-incorrecto"),
            ({"marker":"otra-revision"},"pagina-de-otra-revision"),
        ):
            self.rejected(reason,origin=self.change_page(self.origin,**kw))

    def test_incompatible_page_repeated(self):
        c=self.origin.snapshot
        other=replace(c.pages[0],rows=(SUCCESS[:-2]+(1,"eventos"),))
        self.rejected("pagina-repetida-incompatible",origin=replace(
            self.origin,snapshot=replace(c,pages=c.pages+(other,))))

    def test_manifest_count_provenance_schema_scope(self):
        c=self.origin.snapshot
        for changes,reason in (
            ({"total":2},"manifiesto-total-incoherente"),
            ({"total":True},"manifiesto-total-invalido"),
            ({"page_sizes":(0,1)},"manifiesto-paginas-invalidas"),
            ({"provenance":"fuente-ajena"},"procedencia-incorrecta"),
            ({"schema":"ejecuciones/v2"},"esquema-o-version-incorrectos"),
            ({"scope":Scope("otro","trabajo-ficticio")},"alcance-incorrecto"),
        ):
            x=replace(c.before,**changes)
            self.rejected(reason,origin=replace(self.origin,snapshot=replace(c,before=x,after=x)))

    def test_wrong_identity_both_roles_and_changed_after(self):
        for k,r in (("origin", self.origin),("dest", self.dest)):
            c=r.snapshot
            wrong=replace(c.before,identity="otro")
            self.rejected("identidad-incorrecta",**{k:replace(r,snapshot=replace(c,before=wrong,after=wrong))})
            self.rejected("identidad-incorrecta",**{k:replace(r,snapshot=replace(c,after=wrong))})
            self.rejected("evidencia-cambio-durante-captura",**{k:replace(r,snapshot=replace(
                c,after=replace(c.after,marker="marcador-cambiado")))})

    def test_closed_columns_missing_duplicate_or_wrong_label(self):
        p=self.origin.snapshot.pages[0]
        for columns in (p.columns[:-1], p.columns[:-1]+(p.columns[0],),
                        p.columns[:-1]+("tamaño",)):
            self.rejected("columnas-obligatorias",origin=self.change_page(self.origin,columns=columns))
        self.rejected("fila-con-forma",dest=self.change_page(self.dest,rows=(TARGET[:-1],)))

    def test_column_and_page_permutation_and_exact_duplicates(self):
        r=self.with_rows(self.origin,(SUCCESS,SUCCESS))
        pages=tuple(replace(p,columns=p.columns[::-1],rows=tuple(row[::-1] for row in p.rows))
                    for p in r.snapshot.pages[::-1])
        perm=replace(r,snapshot=replace(r.snapshot,pages=pages+(pages[0],)))
        d=self.with_rows(self.dest,(TARGET,TARGET))
        res=self.run_capture(origin=perm,dest=d,proof=reference((SUCCESS,SUCCESS),(TARGET,TARGET)))
        self.assertEqual(res.report,self.run_capture().report)
        self.assertEqual(res.source_evidence.total_rows,2)
        self.assertEqual(res.source_evidence.repeated_pages,1)
        self.assertEqual(res.destination_evidence.total_rows,2)

    def test_invalid_types_units_and_displaced_values_hold_everything(self):
        for raw,reason in (
            (SUCCESS[:-2]+("0","eventos"),"valor-de-metrica-invalido"),
            (SUCCESS[:-2]+(True,"eventos"),"tipo-de-celda-invalido"),
            (SUCCESS[:-2]+(0,"segundos"),"unidad-de-metrica-invalida"),
            ((SUCCESS[2],*SUCCESS[1:]),"universo-de-evidencia-no-cerrado"),
            (SUCCESS[:3]+("sin-fecha",)+SUCCESS[4:],"se requiere texto ISO"),
            (SUCCESS[:5]+("incomplete",)+SUCCESS[6:],"calidad-de-observacion-insuficiente"),
        ):
            with self.subTest(raw=raw):
                self.rejected(reason,origin=self.with_rows(self.origin,(SUCCESS,raw)))

    def test_conflicting_rows_and_candidates_not_composed(self):
        different=SUCCESS[:-2]+(1,"eventos")
        self.rejected("observacion-duplicada-contradictoria",origin=self.with_rows(self.origin,(SUCCESS,different)))
        later=different[:3]+("2038-02-21T00:00:06Z",)+different[4:]
        self.rejected("historia-de-ejecucion-contradictoria",
                      origin=self.with_rows(self.origin,(SUCCESS,later)))
        bad=TARGET[:4]+("2038-02-21T00:02:00Z",)+TARGET[5:]
        self.rejected("candidato-duplicado-contradictorio",dest=self.with_rows(self.dest,(TARGET,bad)))
        self.rejected("enlace-incompleto-o-ajeno",dest=self.with_rows(self.dest,(
            TARGET[:5]+("fuente-ficticia",None,None),)))

    def test_occupied_candidate_functional_not_acquisition_failure(self):
        occupied=TARGET[:5]+("fuente-ficticia","copia-ajena","b"*64)
        res=self.run_capture(dest=self.with_rows(self.dest,(occupied,)),proof=reference(destination_rows=(occupied,)))
        self.assertEqual(res.status,"revision-en-seco")
        self.assertTrue(res.needs_human)
        self.assertEqual([f.kind for f in res.report.findings],[FindingKind.CONFLICT])
        self.assertEqual(res.destination_evidence.total_rows,1)

    def test_no_proof_or_proof_from_different_revision(self):
        self.rejected("prueba-de-cierre-ausente",proof=None)
        r=reference()
        self.rejected("prueba-de-cierre-no-corresponde-a-lectura",
                      proof=replace(r,destination=replace(r.destination,marker="otra-revision")))

    def test_out_of_job_binding_reproduces_auditor_and_closes_domain(self):
        item=self.run_capture().report.findings[0]
        obs,=item.reconciliation.observations
        record,=item.reconciliation.candidates
        other=replace(record,record_id="registro-otro-trabajo",job_id="otro-trabajo")
        prior=Binding(obs.execution,"a"*64,other.record_id)
        universe=review(Case(1,(obs,),(record,other),POLICY,
                             Snapshot(DESTINATION_REVISION,(prior,)),DESTINATION_REVISION))
        self.assertIs(universe.findings[0].kind,FindingKind.CONFLICT)
        self.assertEqual(universe.findings[0].reason,"execution-already-recorded")
        other_row=(other.record_id,other.source,other.job_id,*TARGET[3:5],
                   obs.source,obs.execution_id,prior.proposal_id)
        proof=reference(destination_rows=(TARGET,other_row))
        self.rejected("universo-de-evidencia-no-cerrado",proof=proof)
        result=self.run_capture(dest=self.with_rows(self.dest,(TARGET,other_row)),proof=proof)
        self.assertEqual(result.report,replace(universe,coverage=tuple(
            c for c in universe.coverage if c.record.record_id==record.record_id)))
        self.assertEqual(result.report.findings,universe.findings)
        self.assertTrue(result.needs_human)

    def test_cross_job_observation_reproduces_auditor_and_rejects(self):
        item=self.run_capture().report.findings[0]
        obs,=item.reconciliation.observations
        record,=item.reconciliation.candidates
        other=replace(obs,job_id="otro-trabajo")
        universe=review(Case(1,(obs,other),(record,),POLICY,
                             Snapshot(DESTINATION_REVISION,()),DESTINATION_REVISION))
        self.assertIs(universe.findings[0].kind,FindingKind.HELD)
        self.assertIn("job_id",universe.findings[0].reconciliation.reasons)
        other_row=SUCCESS[:2]+(other.job_id,)+SUCCESS[3:]
        proof=reference(origin_rows=(SUCCESS,other_row))
        self.rejected("universo-de-evidencia-no-cerrado",proof=proof)
        self.rejected("contradictoria",origin=self.with_rows(self.origin,(SUCCESS,other_row)),proof=proof)

    def test_other_job_positive_not_emitted_outside_functional_scope(self):
        other=SUCCESS[:1]+("copia-otra","otro-trabajo")+SUCCESS[3:]
        other_record=("registro-otro",TARGET[1],"otro-trabajo",*TARGET[3:])
        proof=reference((SUCCESS,other),(TARGET,other_record))
        result=self.run_capture(origin=self.with_rows(self.origin,(SUCCESS,other)),
                                dest=self.with_rows(self.dest,(TARGET,other_record)),proof=proof)
        self.assertEqual(result.source_evidence.total_rows,2)
        self.assertEqual(result.destination_evidence.total_rows,2)
        self.assertEqual([(i.execution,i.kind) for i in result.report.findings],
                         [(("fuente-ficticia","copia-01"),FindingKind.PROPOSE_SUCCESS)])

    def test_published_coverage_two_jobs_matches_scoped_full_oracle(self):
        item=self.run_capture().report.findings[0]
        observation,=item.reconciliation.observations
        record,=item.reconciliation.candidates
        other=replace(observation,execution_id="copia-otra",job_id="otro-trabajo")
        other_record=replace(record,record_id="registro-otro",job_id="otro-trabajo")
        other_raw=SUCCESS[:1]+(other.execution_id,other.job_id)+SUCCESS[3:]
        other_record_raw=(other_record.record_id,TARGET[1],other_record.job_id,*TARGET[3:])
        for have_local in (True,False):
            with self.subTest(have_local=have_local):
                rows=(SUCCESS,other_raw) if have_local else (other_raw,)
                observations=(observation,other) if have_local else (other,)
                expected=(record,other_record)
                records=(TARGET,other_record_raw)
                result=self.run_capture(origin=self.with_rows(self.origin,rows),
                                        dest=self.with_rows(self.dest,records),
                                        proof=reference(rows,records))
                full=review(Case(1,observations,expected,POLICY,Snapshot(DESTINATION_REVISION,()),
                                 DESTINATION_REVISION))
                by_record={c.record.record_id:c for c in full.coverage}
                self.assertEqual(by_record[other_record.record_id].status,"observacion-en-ventana")
                self.assertEqual(by_record[other_record.record_id].in_window,(other.execution,))
                self.assertEqual(result.report.coverage,(by_record[record.record_id],))
                self.assertEqual(result.report.coverage[0].status,
                                 "observacion-en-ventana" if have_local else "no-observado")
                self.assertEqual(result.coverage_scope,ORIGIN_PLAN.scope)
                self.assertEqual(result.destination_evidence.total_rows,2)
                self.assertNotIn(other.execution,[f.execution for f in result.report.findings])
                if not have_local:
                    self.assertFalse(result.report.findings)

    def test_stale_destination_rejected_before_review(self):
        result=self.rejected("revision-de-partida-obsoleta",revision="revision-antigua")
        self.assertEqual(result.destination_evidence.marker_after,DESTINATION_REVISION)
