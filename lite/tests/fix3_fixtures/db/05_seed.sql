-- seed data (reference values as of 2024 Q1 load)
SET DEFINE OFF;

INSERT INTO mcs_merchant (merchant_id, legal_name, mcc, fee_tier, custom_bps, status, opened_dt) VALUES ('M0000001', 'Acme Grocers', 5411, 'A', NULL, 'A', TO_DATE('2019-03-01','YYYY-MM-DD'));
INSERT INTO mcs_merchant (merchant_id, legal_name, mcc, fee_tier, custom_bps, status, opened_dt) VALUES ('M0000002', 'Blue Fuel Stops', 5541, 'B', NULL, 'A', TO_DATE('2020-07-15','YYYY-MM-DD'));
INSERT INTO mcs_merchant (merchant_id, legal_name, mcc, fee_tier, custom_bps, status, opened_dt) VALUES ('M0000003', 'Cobalt Airlines', 4511, 'D', 180, 'A', TO_DATE('2018-01-20','YYYY-MM-DD'));
INSERT INTO mcs_merchant (merchant_id, legal_name, mcc, fee_tier, custom_bps, status, opened_dt) VALUES ('M0000004', 'Dune Electronics', 5732, 'C', NULL, 'S', TO_DATE('2021-11-02','YYYY-MM-DD'));
INSERT INTO mcs_merchant (merchant_id, legal_name, mcc, fee_tier, custom_bps, status, opened_dt) VALUES ('M0000005', 'Ember Online Casino', 7995, 'B', NULL, 'A', TO_DATE('2022-02-14','YYYY-MM-DD'));
INSERT INTO mcs_merchant (merchant_id, legal_name, mcc, fee_tier, custom_bps, status, opened_dt) VALUES ('M0000006', 'Fjord Utilities', 4900, 'C', NULL, 'A', TO_DATE('2017-09-09','YYYY-MM-DD'));
INSERT INTO mcs_merchant (merchant_id, legal_name, mcc, fee_tier, custom_bps, status, opened_dt) VALUES ('M0000007', 'Gale Gift Cards', 5999, 'A', NULL, 'A', TO_DATE('2023-05-05','YYYY-MM-DD'));
INSERT INTO mcs_merchant (merchant_id, legal_name, mcc, fee_tier, custom_bps, status, opened_dt) VALUES ('M0000008', 'Harbor Bistro', 5812, 'A', 0, 'A', TO_DATE('2024-01-03','YYYY-MM-DD'));

INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('VIS', 'CR', 'CP', 160, 10, TO_DATE('2023-01-01','YYYY-MM-DD'), TO_DATE('2023-12-31','YYYY-MM-DD'));
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('VIS', 'CR', 'CP', 151, 10, TO_DATE('2024-01-01','YYYY-MM-DD'), TO_DATE('2025-03-31','YYYY-MM-DD'));
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('VIS', 'CR', 'CP', 155, 10, TO_DATE('2025-04-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('VIS', 'CR', 'CNP', 195, 10, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('VIS', 'DB', 'CP', 80, 15, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('VIS', 'DB', 'CNP', 135, 15, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('VIS', 'PP', 'CP', 115, 15, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('VIS', 'PP', 'CNP', 160, 15, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('MCD', 'CR', 'CP', 155, 10, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('MCD', 'CR', 'CNP', 190, 10, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('MCD', 'DB', 'CP', 85, 15, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('MCD', 'DB', 'CNP', 140, 15, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('MCD', 'PP', 'CP', 120, 15, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('AMX', 'CR', 'CP', 230, 0, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('AMX', 'CR', 'CNP', 265, 0, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('AMX', 'DB', '*', 180, 0, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('AMX', 'PP', 'CP', 200, 0, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('AMX', 'PP', 'CNP', 240, 0, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('DSC', 'CR', 'CP', 143, 5, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('DSC', 'CR', 'CNP', 172, 5, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('DSC', 'DB', 'CP', 79, 10, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('DSC', 'DB', 'CNP', 130, 10, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('DSC', 'PP', 'CP', 110, 10, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);
INSERT INTO mcs_interchange_rate (scheme, card_type, entry_class, bps, fixed_cents, eff_from, eff_to) VALUES ('DSC', 'PP', 'CNP', 150, 10, TO_DATE('2024-01-01','YYYY-MM-DD'), NULL);

INSERT INTO mcs_scheme_param (scheme, cb_window_days, assess_bps) VALUES ('VIS', 120, 13);
INSERT INTO mcs_scheme_param (scheme, cb_window_days, assess_bps) VALUES ('MCD', 90, 14);
INSERT INTO mcs_scheme_param (scheme, cb_window_days, assess_bps) VALUES ('AMX', 180, 0);
INSERT INTO mcs_scheme_param (scheme, cb_window_days, assess_bps) VALUES ('DSC', 45, 11);

INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2024-01-01','YYYY-MM-DD'), 'New Year');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2024-05-27','YYYY-MM-DD'), 'Memorial Day');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2024-06-19','YYYY-MM-DD'), 'Juneteenth');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2024-07-04','YYYY-MM-DD'), 'Independence Day');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2024-09-02','YYYY-MM-DD'), 'Labor Day');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2024-11-11','YYYY-MM-DD'), 'Veterans Day');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2024-11-28','YYYY-MM-DD'), 'Thanksgiving');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2024-12-25','YYYY-MM-DD'), 'Christmas');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2025-01-01','YYYY-MM-DD'), 'New Year');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2025-05-26','YYYY-MM-DD'), 'Memorial Day');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2025-07-04','YYYY-MM-DD'), 'Independence Day');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2025-09-01','YYYY-MM-DD'), 'Labor Day');
INSERT INTO mcs_holiday (holiday_dt, description) VALUES (TO_DATE('2025-12-25','YYYY-MM-DD'), 'Christmas');

INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000001', 'B00042', 'VIS', 'CR', 'CP', 4599, TO_DATE('2024-03-13','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000001', 'B00042', 'MCD', 'DB', 'CP', 1250, TO_DATE('2024-03-13','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000001', 'B00042', 'AMX', 'CR', 'CNP', 32000, TO_DATE('2024-03-14','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000002', 'B00042', 'VIS', 'CR', 'CP', 6500, TO_DATE('2024-03-13','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000002', 'B00042', 'DSC', 'DB', 'CP', 4200, TO_DATE('2024-03-14','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000003', 'B00042', 'VIS', 'CR', 'CNP', 250000, TO_DATE('2024-03-12','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000003', 'B00042', 'AMX', 'CR', 'CNP', 180000, TO_DATE('2024-03-13','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000004', 'B00042', 'VIS', 'CR', 'CP', 9900, TO_DATE('2024-03-13','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000005', 'B00042', 'MCD', 'CR', 'CNP', 10000, TO_DATE('2024-03-14','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000005', 'B00042', 'MCD', 'PP', 'CNP', 2500, TO_DATE('2024-03-14','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000006', 'B00042', 'VIS', 'DB', 'CP', 15432, TO_DATE('2024-03-13','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000007', 'B00042', 'DSC', 'PP', 'CNP', 5000, TO_DATE('2024-03-14','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000007', 'B00042', 'AMX', 'DB', 'CP', 2599, TO_DATE('2024-03-14','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000008', 'B00042', 'VIS', 'CR', 'CP', 3333, TO_DATE('2024-03-14','YYYY-MM-DD'), 'CLEARED');
INSERT INTO mcs_txn (txn_id, merchant_id, batch_id, scheme, card_type, entry_class, amount_cents, txn_date, status) VALUES (mcs_txn_seq.NEXTVAL, 'M0000008', 'B00042', 'VIS', 'CR', 'CP', 67, TO_DATE('2024-03-14','YYYY-MM-DD'), 'CLEARED');

COMMIT;
