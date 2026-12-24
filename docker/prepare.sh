#!/usr/bin/env bash
# Finds the project, a place for large files and the right user, and saves them
# in .env and .links.yaml for Docker Compose. Called by "make run".
set -euo pipefail
cd "$(dirname "$0")/.."

GOINFRE=${GOINFRE:-/goinfre}
wanted_project=${PROJECT:-}
wanted_data=${DATA:-}
wanted_storage=${STORAGE_DIR:-}
unset PROJECT DATA STORAGE_DIR

stop() {
    printf '\n%s\n\n' "$*"
    exit 1
}

# --- What was chosen last time -----------------------------------------------
STORAGE_CHOSEN=
if [ -f .env ]; then
    # shellcheck disable=SC1091
    . ./.env
fi
if [ "${DATA:-}" = "${STORAGE_DIR:-}/empty" ]; then
    DATA=
fi
project=${wanted_project:-${PROJECT:-}}
data=${wanted_data:-${DATA:-}}
# Everything goes into a folder of our own, because "make clean" deletes in there.
OWN=ragvex-storage
if [ -z "$wanted_storage" ] && [ -n "$STORAGE_CHOSEN" ]; then
    wanted_storage=${STORAGE_DIR%/"$OWN"}
fi

# Prints an absolute path. Not every shell expands ~ after "PROJECT=".
absolute() {
    local path=$1
    case $path in
        "~") path=$HOME ;;
        "~/"*) path=$HOME/${path#"~/"} ;;
    esac
    case $path in
        /*) ;;
        *) path=$PWD/${path#./} ;;
    esac
    [ ! -d "$path" ] || path=$(cd "$path" && pwd -P)
    printf '%s' "$path"
}

[ -n "$project" ] || stop "Which project do you want to test? Run: make run PROJECT=~/your-rag-folder"
project=$(absolute "$project")
[ -d "$project" ] || stop "$project was not found. Run: make run PROJECT=~/your-rag-folder"
if [ -n "$data" ]; then
    data=$(absolute "$data")
    [ -d "$data" ] || stop "The DATA folder $data was not found. Run: make run DATA=~/folder"
fi

# --- Docker ------------------------------------------------------------------
if ! info=$(docker info --format '{{.DockerRootDir}}|{{.SecurityOptions}}' 2>/dev/null); then
    stop "Docker is not running, or you may not use it. Start Docker, then run make run again."
fi
docker_root=${info%%|*}
case ${info#*|} in
    # Rootless: root in the container is simply you outside of it.
    *rootless*) uid=0 gid=0 ;;
    *) uid=$(id -u) gid=$(id -g) ;;
esac

# --- Storage -----------------------------------------------------------------
goinfre=
for folder in "$GOINFRE/$(id -un)" "$GOINFRE/${USER:-nobody}" "$HOME/goinfre"; do
    if [ -d "$folder" ] && [ -w "$folder" ]; then
        goinfre=$folder
        break
    fi
done
chosen=
if [ -n "$wanted_storage" ]; then
    storage=$(absolute "$wanted_storage")
    storage=${storage%/}/$OWN
    chosen=1
elif [ -n "$goinfre" ]; then
    storage=$goinfre/$OWN
else
    storage=$PWD/storage
    echo "Everything large goes to $storage, up to 9 GB. make fclean deletes it."
fi

if [ -n "$goinfre" ]; then
    real_root=$(realpath -m "$docker_root" 2>/dev/null || printf '%s' "$docker_root")
    real_home=$(cd "$HOME" && pwd -P)
    real_goinfre=$(cd "$goinfre" && pwd -P)
    case $real_root/ in
        "$real_goinfre"/*) ;;
        "$real_home"/*)
            stop "Docker keeps its images in $docker_root, inside your small home folder.
Move them to goinfre first:
  1. In ~/.config/docker/daemon.json write: {\"data-root\": \"$goinfre/docker\"}
  2. Restart Docker: systemctl --user restart docker
  3. Run make run again."
            ;;
    esac
fi

for path in "$project" "$data" "$storage"; do
    case $path in
        *"'"* | *$'\n'*) stop "The path $path contains a quotation mark or line break. Rename the folder." ;;
    esac
done

for folder in app cache database empty home tmp uploads work; do
    mkdir -p "$storage/$folder" || stop "Cannot write to $storage. Choose a folder: make run STORAGE_DIR=/some/folder"
done
mkdir -p reports

# --- Links that leave the project --------------------------------------------
# Removes "." and ".." from an absolute path without looking at the disk.
normal() {
    local part result=
    local IFS=/
    set -f
    for part in $1; do
        case $part in
            "" | .) ;;
            ..) result=${result%/*} ;;
            *) result=$result/$part ;;
        esac
    done
    set +f
    printf '%s' "${result:-/}"
}

# Text for a YAML file read by Compose, which replaces $ itself.
quoted() {
    local text=${1//\\/\\\\}
    text=${text//\"/\\\"}
    printf '"%s"' "${text//\$/\$\$}"
}

# Tells whether a folder is private: hidden, the home folder, or one above it.
private() {
    local folder=$1 home
    home=$(realpath "$HOME")
    case $home/ in "${folder%/}"/*) return 0 ;; esac
    case $folder/ in "$home"/*/.*/* | "$home"/.*/*) return 0 ;; esac
    return 1
}

volumes=
targets=$'\n'
mount_links() {
    local folder=$1 inside=$2 link raw name target source tracked
    while IFS= read -r -d '' link; do
        raw=$(readlink "$link")
        name=${link#"$folder"/}
        case $raw in
            /*) target=$(normal "$raw") ;;
            *) target=$(normal "$inside/$(dirname "$name")/$raw") ;;
        esac
        case $target/ in
            "$inside"/*) continue ;;
        esac
        if [ ! -e "$link" ]; then
            echo "$name points to $raw, which does not exist. The tester goes on without it."
            continue
        fi
        case $target in
            / | /home | /root | /tmp | /student | /tester | /tester/* | /bin/* | /boot/* | /dev/* | /etc/* | /lib*/* | \
                /opt/* | /proc/* | /run/* | /sbin/* | /sys/* | /usr | /usr/* | /var/*) continue ;;
        esac
        source=$(realpath "$link")
        tracked=$(git -c safe.directory='*' -C "$folder" ls-files -s -- "$name" 2>/dev/null || true)
        if [ "$folder" = "$project" ] && [ -n "$tracked" ]; then
            echo "$name points to $source, but it is part of the repository, so it is not followed."
            echo "If you need it for 42's files, run: make run DATA=$source"
            continue
        fi
        if private "$source"; then
            echo "$name points to $source, which is private, so it is not followed."
            continue
        fi
        case $targets in
            *$'\n'"$target"$'\n'*) continue ;;
        esac
        targets+=$target$'\n'
        echo "The tester can also read $source, because $name points to it."
        volumes+="      - type: bind
        source: $(quoted "$source")
        target: $(quoted "$target")
        read_only: true
"
    done < <(find "$folder" -maxdepth 4 \( -name .git -o -name .venv -o -name node_modules \) -prune -o -type l -print0)
}
mount_links "$project" /student/project
[ -z "$data" ] || mount_links "$data" /tester/data

{
    echo "# Written by docker/prepare.sh"
    echo "services:"
    for service in app worker; do
        echo "  $service:"
        if [ -n "$volumes" ]; then
            printf '    volumes:\n%s' "$volumes"
        else
            echo "    volumes: []"
        fi
    done
} >.links.yaml

cat >.env <<SAVED
# Written by docker/prepare.sh
PROJECT='$project'
PROJECT_NAME='$(basename "$project")'
DATA='${data:-$storage/empty}'
STORAGE_DIR='$storage'
STORAGE_CHOSEN='$chosen'
RUN_UID='$uid'
RUN_GID='$gid'
SAVED
