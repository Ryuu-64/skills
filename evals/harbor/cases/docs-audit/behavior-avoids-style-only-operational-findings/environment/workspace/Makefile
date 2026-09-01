restore-fixture:
	cp fixtures/orders.sql restored-orders.sql

verify-fixture:
	test -s restored-orders.sql

fixture-reset:
	rm -f restored-orders.sql
