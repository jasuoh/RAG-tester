# Compose would prefer these to the checked paths in .env, and make passes them on.
WITHOUT = env -u PROJECT -u PROJECT_NAME -u DATA -u STORAGE_DIR -u RUN_UID -u RUN_GID
COMPOSE = $(WITHOUT) docker compose --project-directory docker --env-file .env -f docker/compose.yaml -f .links.yaml $(COMPOSE_EXTRA)
# Files made by a container may belong to an id you cannot delete, so a container deletes them.
DELETE = $(COMPOSE) run --rm --no-deps -T --workdir / worker sh -c

# Fails if the tester runs on a storage folder that was deleted, so that it starts again.
ALIVE = $(COMPOSE) exec -T app python -c "import urllib.request as r; r.urlopen('http://localhost:4242/api/runs', timeout=4)"

# Somebody may have deleted the image, which "make clean" needs.
IMAGE = docker image inspect ragvex >/dev/null 2>&1 || $(COMPOSE) build --quiet app

.DEFAULT_GOAL := help
.PHONY: help run stop clean fclean re lint test

help:
	@echo "make run PROJECT=~/rag   start the tester on a project"
	@echo "make stop                stop it, nothing is lost"
	@echo "make clean               also delete temporary copies"
	@echo "make fclean              also delete downloads, history and the image"
	@echo "make re                  fclean, then run"

run:
	@bash docker/prepare.sh
	@$(ALIVE) >/dev/null 2>&1 || $(COMPOSE) down --remove-orphans >/dev/null 2>&1 || true
	@$(COMPOSE) up --detach --build --remove-orphans --wait
	@echo
	@echo "The tester is running: http://localhost:4242"

stop: .env
	@$(COMPOSE) down --remove-orphans

clean: stop
	@$(IMAGE)
	@$(DELETE) 'cd /tester/storage && rm -rf work try app tmp'
	@echo "Temporary copies are deleted."

fclean: .env
	@printf 'Delete all downloads and the history of the tester? Files in reports/ stay. [y/N] '
	@read -r answer && [ "$$answer" = y ] || { echo "Nothing was deleted."; exit 1; }
	@$(COMPOSE) down --remove-orphans
	@$(IMAGE)
	@$(DELETE) 'cd /tester/storage && rm -rf work try app tmp cache database empty home uploads'
	@$(COMPOSE) down --remove-orphans --rmi all
	@echo "Everything except reports/ is deleted."

re: fclean
	@$(MAKE) --no-print-directory run

lint test:
	@scripts/check.sh

.env:
	@echo "Nothing to do: the tester was never started. Run: make run PROJECT=~/your-rag-folder"
	@exit 1
