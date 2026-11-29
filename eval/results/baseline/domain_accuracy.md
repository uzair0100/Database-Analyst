# Accuracy on domain words

date: 2026-11-29T20:31, commit: 39d1632, whisper: base.en, llm: openai/gpt-oss-120b, llm_fallback: qwen/qwen3.8-27b

| Set | Questions | Domain values | Raw % | Corrected % | Fixes | False corrections | Other wrong changes | Clarified | ...right option offered | Database name heard |
|---|---|---|---|---|---|---|---|---|---|---|
| Recorded (human) | 30 | 35 | 51.4 | 60.0 | 3 | 0 | 2 | 8 | 3 | 29 |
| Synthetic (Piper voice) | 30 | 35 | 57.1 | 71.4 | 5 | 0 | 0 | 2 | 1 | 30 |

A value counts if it appears as whole words, ignoring capitals, accents and punctuation. A false correction replaced a word that had been heard correctly. The synthetic voice is an English voice and mispronounces Portuguese names.

## Recorded (human)

| id | Expected | Raw transcript | Raw | Corrected text | Corr. | False corrections | Asked |
|---|---|---|---|---|---|---|---|
| q01 | sao paulo | How many customers are in sao paulo in olist? | ✔ | How many customers are in sao paulo in olist? | ✔ |  |  |
| q02 | rio de janeiro | How many orders came from rio de janeiro, olist? | ✔ | How many orders came from rio de janeiro, olist? | ✔ |  |  |
| q03 | sao bernardo do campo | How many customers are in Saub Bernardo, Do Campo in olist, | ✘ | How many customers are in Saub sao bernardo do campo in olist, | ✔ |  |  |
| q04 | ribeirao preto | What is the total payment value for customers in Rippiro, pronto in olist? | ✘ | What is the total payment value for customers in Rippiro, pronto in olist? | ✘ |  | pronto? porto, portao, toronto |
| q05 | florianopolis | How many orders came from Florian, no polish in olist? | ✘ | How many orders came from floriano, no polish in olist? | ✘ |  |  |
| q06 | curitiba | How many sellers are in Curitiba in oldest? | ✔ | How many sellers are in curitiba in oldest? | ✔ |  |  |
| q07 | campinas, guarulhos | number of customers in campinas and guar no lis osts in otest. | ✔ ✘ | number of customers in campinas and guar no lis osts in olist. | ✔ ✘ |  | guar? guara, guaira, guarai; no lis? anapolis, eunapolis, nilopolis |
| q08 | ibitinga | How many sellers are in EB, Tinga, in Olist? | ✘ | How many sellers are in EB, Tinga, in Olist? | ✘ |  | EB, Tinga? ibitinga, tabatinga |
| q09 | SP, RJ | number of customers in the state, sp and rj in olist. | ✔ ✔ | number of customers in the state, sp and rj in olist. | ✔ ✔ |  |  |
| q10 | boleto | How many payments were made by Bo Lato in Olist? | ✘ | How many payments were made by boleto in Olist? | ✔ |  |  |
| q11 | credit_card | is the total payment value by credit card in olist. | ✔ | is the total payment value by credit card in olist. | ✔ |  |  |
| q12 | voucher, debit_card | payments used voucher or debit card in olist. | ✔ ✔ | payments used voucher or debit card in olist. | ✔ ✔ |  |  |
| q13 | health_beauty | How many products are in health beauty category in olist? | ✔ | How many products are in health beauty category in olist? | ✔ |  |  |
| q14 | bed_bath_table | total sales value of the bad part table category in olist. | ✘ | total sales value of the bad part table category in olist. | ✘ |  |  |
| q15 | cama_mesa_banho | How many products are in cama mesa banho in olist? | ✔ | How many products are in cama mesa banho in olist? | ✔ |  |  |
| q16 | Iron Maiden | album, does Iron Maiden have in chinook? | ✔ | album, does Iron Maiden have in chinook? | ✔ |  |  |
| q17 | Led Zeppelin | X does let Zeppelin have in chinook. | ✘ | X does let Zeppelin have in chinook. | ✘ |  | let Zeppelin? led zeppelin, led zeppelin ii |
| q18 | Antônio Carlos Jobim | how many tracks are by Antonio Carlos Jobim in chinook | ✔ | how many tracks are by Antônio Carlos Jobim in chinook | ✔ |  |  |
| q19 | Legião Urbana | list the albums by Li La Guiao, Gurbana, in chinook. | ✘ | list the albums by Li La Guiao, Gurbana, in chinook. | ✘ |  |  |
| q20 | Os Paralamas Do Sucesso | album by o s para para lemas do successo in chinook, | ✘ | album by o s para para lemas do sucesso in chinook, | ✘ |  | para? parai, parau; para? parai, parau |
| q21 | Cássia Eller | How many tracks does Casia, L.R. have in chinook? | ✘ | How many tracks does cassia, L.R. have in chinook? | ✘ |  |  |
| q22 | Mötley Crüe | How many albums does Motley crew have in chinook? | ✘ | How many albums does motley crue have in chinook? | ✔ |  |  |
| q23 | Bossa Nova | How many tracks are in boza, nova, genre in chinook? | ✘ | How many tracks are in boza, nova, genre in chinook? | ✘ |  | boza, nova? bossa nova, boa nova |
| q24 | Heavy Metal | tracks are in the heavy metal genre in chinook. | ✔ | tracks are in the Heavy Metal genre in chinook. | ✔ |  |  |
| q25 | Hip Hop/Rap | portal sales of hip hop slash trap genre in chinook. | ✘ | portal sales of hip hop slash traipu genre in chinook. | ✘ |  | portal? portel, portela, portugal |
| q26 | Jazz, Blues | number of jazz and blues tracks in chinook | ✔ ✔ | number of Jazz and Blues tracks in chinook | ✔ ✔ |  |  |
| q27 | São José dos Campos | How many invoices were built to sao, doze, dos, campos, in chinook? | ✘ | How many invoices were built to sao, doze, dos, campos, in chinook? | ✘ |  | campos, in? campos novos, campinas |
| q28 | Czech Republic | is the total invoice amount from Jack Republic in chinook | ✘ | is the total invoice amount from Jack Republic in chinook | ✘ |  |  |
| q29 | United Kingdom | customers are in united kingdom in chinook | ✔ | customers are in United Kingdom in chinook | ✔ |  |  |
| q30 | Germany, France | compare the total invoice amount for Germany and for us in chinook. | ✔ ✘ | compare the total invoice amount for Germany and for us in chinook. | ✔ ✘ |  |  |

## Synthetic (Piper voice)

| id | Expected | Raw transcript | Raw | Corrected text | Corr. | False corrections | Asked |
|---|---|---|---|---|---|---|---|
| q01 | sao paulo | How many customers are in sao paulo in olist? | ✔ | How many customers are in sao paulo in olist? | ✔ |  |  |
| q02 | rio de janeiro | How many orders came from rio de janeiro in olist? | ✔ | How many orders came from rio de janeiro in olist? | ✔ |  |  |
| q03 | sao bernardo do campo | How many customers are in Sal Bernardo Du Campo in olist? | ✘ | How many customers are in Sal sao bernardo do campo in olist? | ✔ |  |  |
| q04 | ribeirao preto | What is the total payment value for customers and Ribeiro prito in olist? | ✘ | What is the total payment value for customers and ribeirao preto in olist? | ✔ |  |  |
| q05 | florianopolis | How many orders came from Florian Opolis in Olist? | ✘ | How many orders came from florianopolis in Olist? | ✔ |  |  |
| q06 | curitiba | How many sellers are in curateba in olist? | ✘ | How many sellers are in curateba in olist? | ✘ |  |  |
| q07 | campinas, guarulhos | compare the number of customers and campinas and gorillos in olist | ✔ ✘ | compare the number of customers and campinas and gorillos in olist | ✔ ✘ |  | gorillos? guarulhos, sao carlos |
| q08 | ibitinga | How many sellers are in Ibai Dinga in olist? | ✘ | How many sellers are in ibitinga in olist? | ✔ |  |  |
| q09 | SP, RJ | Compare the number of customers in the state's SB and RJ in olist | ✘ ✔ | Compare the number of customers in the state's SB and rj in olist | ✘ ✔ |  |  |
| q10 | boleto | How many payments were made by Bellido in olist? | ✘ | How many payments were made by Bellido in olist? | ✘ |  |  |
| q11 | credit_card | What is the total payment value by credit card in olist? | ✔ | What is the total payment value by credit card in olist? | ✔ |  |  |
| q12 | voucher, debit_card | How many payments used voucher or debit card in olist? | ✔ ✔ | How many payments used voucher or debit card in olist? | ✔ ✔ |  |  |
| q13 | health_beauty | How many products are in the health beauty category in olist? | ✔ | How many products are in the health beauty category in olist? | ✔ |  |  |
| q14 | bed_bath_table | What is the total sales value of the bed bath table category in olist? | ✔ | What is the total sales value of the bed bath table category in olist? | ✔ |  |  |
| q15 | cama_mesa_banho | How many products or encoma mesa banho in olist? | ✘ | How many products or encoma mesa banho in olist? | ✘ |  |  |
| q16 | Iron Maiden | How many albums does Iron Maiden have in chinook? | ✔ | How many albums does Iron Maiden have in chinook? | ✔ |  |  |
| q17 | Led Zeppelin | How many tracks does Led Zeppelin have in chinook? | ✔ | How many tracks does Led Zeppelin have in chinook? | ✔ |  |  |
| q18 | Antônio Carlos Jobim | how many tracks are by Antonio Carlos Jabimin Chinook | ✘ | how many tracks are by antonio carlos Jabimin Chinook | ✘ |  |  |
| q19 | Legião Urbana | List the albums by La Gia or Bana in chinook | ✘ | List the albums by La Gia or Bana in chinook | ✘ |  |  |
| q20 | Os Paralamas Do Sucesso | List the albums by O.S. Paralamas due to seso in chinook | ✘ | List the albums by O.S. Paralamas due to seso in chinook | ✘ |  |  |
| q21 | Cássia Eller | How many tracks does casia eler have in chinook? | ✘ | How many tracks does cassia eller have in chinook? | ✔ |  |  |
| q22 | Mötley Crüe | How many albums does Merkley crew have in chinook? | ✘ | How many albums does Merkley crew have in chinook? | ✘ |  |  |
| q23 | Bossa Nova | How many tracks are in the bossa nova genre in chinook? | ✔ | How many tracks are in the Bossa Nova genre in chinook? | ✔ |  |  |
| q24 | Heavy Metal | How many tracks are in the heavy metal genre in chinook? | ✔ | How many tracks are in the Heavy Metal genre in chinook? | ✔ |  |  |
| q25 | Hip Hop/Rap | What are the total sales of the hip hop slash rap genre in chinook? | ✔ | What are the total sales of the hip hop slash rap genre in chinook? | ✔ |  |  |
| q26 | Jazz, Blues | Compare the number of jazz and blues tracks in chinook | ✔ ✔ | Compare the number of Jazz and Blues tracks in chinook | ✔ ✔ |  |  |
| q27 | São José dos Campos | How many invoices were billed to sao hose dos campos in chinook? | ✘ | How many invoices were billed to sao hose dos campos in chinook? | ✘ |  | campos in? campos novos, campinas |
| q28 | Czech Republic | What is the total invoice amount from Czech Republic in chinook? | ✔ | What is the total invoice amount from Czech Republic in chinook? | ✔ |  |  |
| q29 | United Kingdom | How many customers are in United Kingdom in chinook? | ✔ | How many customers are in United Kingdom in chinook? | ✔ |  |  |
| q30 | Germany, France | compare the total invoice amount for Germany and France in chinook | ✔ ✔ | compare the total invoice amount for Germany and France in chinook | ✔ ✔ |  |  |
