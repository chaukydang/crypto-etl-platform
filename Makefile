COMPOSE=docker compose \
	-f infra/docker/docker-compose.yml \
	--env-file infra/docker/.env

validate:
	$(COMPOSE) config

build:
	$(COMPOSE) build

init:
	$(COMPOSE) up airflow-init

up:
	$(COMPOSE) up -d

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f

ps:
	$(COMPOSE) ps

restart:
	$(COMPOSE) restart

reset:
	$(COMPOSE) down -v