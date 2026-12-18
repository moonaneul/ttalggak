-- For the disposable FR-33 integration schema only.
INSERT INTO reference_sources
    (id,source_name,authority_name,source_url,access_type,created_at,updated_at)
VALUES (90001,'격리 테스트 자료','합성 기관','https://example.invalid/reference','PUBLIC',UTC_TIMESTAMP(6),UTC_TIMESTAMP(6));

INSERT INTO reference_documents
    (id,source_id,original_filename,source_url,sha256,retrieved_at,origin_status,rights_status,
     rights_evidence,rights_reviewed_at,local_storage_key,created_at)
VALUES
    (90001,90001,'fixture-allowed.txt','https://example.invalid/reference/notice',REPEAT('a',64),UTC_TIMESTAMP(6),
     'REAL_OFFICIAL','METADATA_ONLY','격리 시험의 승인 가정',UTC_TIMESTAMP(6),'internal-fixture-key',UTC_TIMESTAMP(6)),
    (90002,90001,'fixture-unreviewed.txt','https://example.invalid/reference/unreviewed',REPEAT('b',64),UTC_TIMESTAMP(6),
     'REAL_OFFICIAL','REVIEW_REQUIRED',NULL,NULL,'internal-unreviewed-key',UTC_TIMESTAMP(6)),
    (90003,90001,'fixture-example.txt','https://example.invalid/reference/example',REPEAT('c',64),UTC_TIMESTAMP(6),
     'ILLUSTRATION','METADATA_ONLY','격리 시험의 승인 가정',UTC_TIMESTAMP(6),'internal-example-key',UTC_TIMESTAMP(6));

INSERT INTO reference_import_batches
    (id,source_id,input_document_id,mapping_version,status,source_row_count,accepted_count,rejected_count,
     duplicate_count,pending_count,started_at,finished_at)
VALUES
    (90001,90001,90001,'test-v1','SUCCEEDED',5,4,0,0,1,UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90002,90001,90001,'test-incomplete','FAILED',1,0,1,0,0,UTC_TIMESTAMP(6),UTC_TIMESTAMP(6));

INSERT INTO reference_projects
    (id,source_id,import_batch_id,external_key,key_method,title,agency_name,source_notice_no,
     budget_amount,tax_treatment,period_days,period_start_basis,actual_start_date,actual_end_date,
     verification_status,publish_status,projection_sha256,created_at,updated_at)
VALUES
    (90001,90001,90001,'ref-test-1','OFFICIAL_ID','격리 시험 100% 전자 기록 조회','합성 기관','비공개 번호',
     9007199254740993,'EXCLUDED',90,'CONTRACT_DATE',NULL,NULL,'VERIFIED','APPROVED',REPEAT('1',64),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90002,90001,90001,'ref-test-2','OFFICIAL_ID','격리 시험 100X 공개 사례','비공개 기관',NULL,
     700000,'INCLUDED',NULL,'UNKNOWN',NULL,NULL,'VERIFIED','APPROVED',REPEAT('2',64),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90003,90001,90001,'ref-test-3','OFFICIAL_ID','격리 시험 권한 검토 전',NULL,NULL,
     NULL,'UNKNOWN',NULL,'UNKNOWN',NULL,NULL,'VERIFIED','APPROVED',REPEAT('3',64),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90004,90001,90001,'ref-test-4','OFFICIAL_ID','격리 시험 예시 자료',NULL,NULL,
     NULL,'UNKNOWN',NULL,'UNKNOWN',NULL,NULL,'VERIFIED','APPROVED',REPEAT('4',64),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90005,90001,90001,'ref-test-5','OFFICIAL_ID','격리 시험 확인 전 자료',NULL,NULL,
     NULL,'UNKNOWN',NULL,'UNKNOWN',NULL,NULL,'UNVERIFIED','DRAFT',REPEAT('5',64),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90006,90001,90002,'ref-test-6','OFFICIAL_ID','격리 시험 실패 적재',NULL,NULL,
     NULL,'UNKNOWN',NULL,'UNKNOWN',NULL,NULL,'VERIFIED','APPROVED',REPEAT('6',64),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6));

INSERT INTO reference_evidence_links
    (id,reference_project_id,document_id,locator,link_confidence,approved_fields_json,reviewed_at,created_at)
VALUES
    (90001,90001,90001,'2쪽 사업 조건','DIRECT_ID',
     JSON_ARRAY('title','sourceName','sourceUrl','locator','agencyName','budgetAmountWon','taxTreatment','periodDays','periodStartBasis'),
     UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90002,90002,90001,'3쪽 사례 목록','DIRECT_ID',JSON_ARRAY('title','sourceName','sourceUrl','locator'),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90003,90003,90002,'1쪽','DIRECT_ID',JSON_ARRAY('title','sourceName','sourceUrl','locator'),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90004,90004,90003,'1쪽','DIRECT_ID',JSON_ARRAY('title','sourceName','sourceUrl','locator'),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90005,90005,90001,'1쪽','DIRECT_ID',JSON_ARRAY('title','sourceName','sourceUrl','locator'),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6)),
    (90006,90006,90001,'1쪽','DIRECT_ID',JSON_ARRAY('title','sourceName','sourceUrl','locator'),UTC_TIMESTAMP(6),UTC_TIMESTAMP(6));
