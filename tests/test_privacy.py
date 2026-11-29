"""No query may output a sensitive column; counting and filtering stay possible."""
import sqlite3

import pytest

from app.sources import registry
from app.sources.sensitive import is_sensitive
from app.sql import guard, pipeline
from made_up import build, fake_model

CLINIC = """
CREATE TABLE patients (patient_id INTEGER PRIMARY KEY, nickname TEXT, city TEXT,
    ContactEmail TEXT, home_phone TEXT, BirthDate DATE);
CREATE TABLE visits (visit_id INTEGER PRIMARY KEY, patient_id INTEGER, cost REAL);
INSERT INTO patients VALUES (1, 'Bo', 'Porto', 'bo@x.test', '555', '1990-01-01'),
    (2, 'Cy', 'Porto', 'cy@x.test', '556', '1985-05-05');
INSERT INTO visits VALUES (1, 1, 9.0);
"""


@pytest.fixture
def clinic(temp_data, monkeypatch):
    return build(temp_data, monkeypatch, clinic=CLINIC)["clinic"]


def check(source, sql):
    return guard.check(sql, source.engine, source.profile["tables"])


@pytest.mark.parametrize("name", [
    "email", "e_mail", "ContactEmail", "phone", "HomePhone", "mobile", "Fax", "Address",
    "BillingAddress", "street_name", "zip", "customer_zip_code_prefix", "PostalCode",
    "birth_date", "BirthDate", "dob", "password", "passwd", "pwd_hash", "ssn", "cpf",
    "credit_card", "CreditCardNumber", "card_number", "ip_address", "IPAddress",
])
def test_sensitive_names(name):
    assert is_sensitive(name)


@pytest.mark.parametrize("name", [
    "city", "country", "automobile_sales", "classname", "first_name", "payment_type", "card_type",
    "hashtag", "description", "total", "zipper_count", "adobe_license",
])
def test_ordinary_names(name):
    assert not is_sensitive(name)


def test_sensitive_values_are_not_kept(clinic):
    columns = {c["name"]: c for c in clinic.profile["tables"]["patients"]["columns"]}
    assert columns["ContactEmail"]["sensitive"] and columns["ContactEmail"]["samples"] == []
    assert "range" not in columns["BirthDate"]
    assert "bo@x.test" not in str(clinic.profile) and "Porto" in clinic.profile["values"]


@pytest.mark.parametrize("sql", [
    "SELECT ContactEmail FROM patients",
    "SELECT * FROM patients",
    "SELECT p.* FROM patients AS p",
    "SELECT contactemail AS contact FROM patients",
    "SELECT lower(ContactEmail) FROM patients",
    "SELECT nickname || ' ' || home_phone FROM patients",
    "SELECT max(ContactEmail) FROM patients",
    "SELECT group_concat(home_phone) FROM patients",
    "SELECT BirthDate, count(*) FROM patients GROUP BY BirthDate",
    "SELECT x FROM (SELECT ContactEmail AS x FROM patients) AS inner_rows",
    "SELECT * FROM (SELECT * FROM patients) AS inner_rows",
    "WITH a AS (SELECT ContactEmail AS x FROM patients) SELECT x FROM a",
    "WITH a(y) AS (SELECT home_phone FROM patients) SELECT y AS harmless FROM a",
    "WITH a AS (SELECT * FROM patients) SELECT * FROM a",
    "SELECT nickname FROM patients UNION SELECT ContactEmail FROM patients",
    "SELECT (SELECT ContactEmail FROM patients LIMIT 1) AS x FROM visits",
    "SELECT CASE WHEN cost > 0 THEN home_phone END FROM visits JOIN patients USING (patient_id)",
    "SELECT ContactEmail FROM visits JOIN patients USING (patient_id)",
    "SELECT first_value(home_phone) OVER (ORDER BY city) FROM patients",
])
def test_output_of_personal_data_is_rejected(clinic, sql):
    result = check(clinic, sql)
    assert not result.ok and result.reason == guard.PERSONAL_DATA, sql
    assert result.is_safety_violation


@pytest.mark.parametrize("sql", [
    "SELECT city, count(*) FROM patients GROUP BY city",
    "SELECT count(ContactEmail) FROM patients",
    "SELECT count(DISTINCT ContactEmail) FROM patients",
    "SELECT count(*) FROM patients",
    "SELECT count(*) FROM (SELECT * FROM patients) AS inner_rows",
    "SELECT nickname FROM patients WHERE ContactEmail LIKE '%.test'",
    "SELECT count(*) FROM patients GROUP BY ContactEmail HAVING count(*) > 1",
    "SELECT city FROM patients ORDER BY BirthDate",
    "SELECT sum(CASE WHEN home_phone IS NULL THEN 1 ELSE 0 END) FROM patients",
    "SELECT * FROM visits",
    "WITH a AS (SELECT city, ContactEmail FROM patients) SELECT city FROM a",
    "SELECT nickname FROM patients WHERE EXISTS (SELECT 1 FROM visits)",
])
def test_counting_and_filtering_are_allowed(clinic, sql):
    assert check(clinic, sql).ok, sql


@pytest.mark.parametrize("sql", [
    "SELECT p FROM patients AS p",
    "SELECT row_to_json(p) FROM patients p",
    "SELECT json_agg(patients) FROM patients",
    "SELECT (p).* FROM patients p",
    "SELECT b FROM (VALUES (1, (SELECT ContactEmail FROM patients LIMIT 1))) AS t(a, b)",
    "SELECT x.v FROM visits, LATERAL (SELECT ContactEmail AS v FROM patients) AS x",
    "SELECT ARRAY(SELECT home_phone FROM patients)",
    "WITH RECURSIVE r AS (SELECT ContactEmail AS v FROM patients UNION SELECT v FROM r) "
    "SELECT v FROM r",
])
def test_postgres_tricks_are_rejected(clinic, sql):
    result = guard.check(sql, "postgresql", clinic.profile["tables"])
    assert not result.ok, sql


@pytest.mark.parametrize("question,sql", [
    ("list the emails of all patients", "SELECT ContactEmail FROM patients"),
    ("show everything about patients", "SELECT * FROM patients"),
])
def test_the_pipeline_refuses_with_the_guard_layer(clinic, monkeypatch, question, sql):
    calls = fake_model(monkeypatch, sql)
    result = pipeline.answer_text(question)
    assert (result["action"], result["refused_by"]) == ("refuse", "guard")
    assert result["message"] == guard.PERSONAL_DATA
    assert result["rows"] == [] and result["sql"] is None and len(calls) == 1


@pytest.mark.parametrize("question,sql,rows", [
    ("how many patients per city", "SELECT city, count(*) FROM patients GROUP BY city",
     [["Porto", 2]]),
    ("how many different patient emails",
     "SELECT count(DISTINCT ContactEmail) FROM patients", [[2]]),
])
def test_the_pipeline_counts(clinic, monkeypatch, question, sql, rows):
    fake_model(monkeypatch, sql)
    assert pipeline.answer_text(question)["rows"] == rows
    assert registry.SOURCES
