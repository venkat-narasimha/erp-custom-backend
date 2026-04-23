.PHONY: build up down logs shell

build:
	docker compose build

up:
	docker compose up -d

down:
	docker compose down

logs:
	docker compose logs -f

logs-api:
	docker compose logs -f api

logs-nginx:
	docker compose logs -f nginx

shell-api:
	docker compose exec api /bin/sh

shell-nginx:
	docker compose exec nginx /bin/sh

test:
	curl http://localhost:8086/health

test-api:
	curl http://localhost:8086/api/v1/supplier/quotations?limit=5

test-react:
	curl http://localhost:8086/supplier-dashboard2/
