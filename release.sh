#!/usr/bin/env bash
# Publish a new yatr release.
#
# Usage: ./release.sh <version>      e.g. ./release.sh 0.2.0
#
# Bumps the version in pyproject.toml, commits, tags v<version> and pushes.
# Other projects install the release from the tag:
#   pip install git+https://github.com/Lufu251/yatr.git@v<version>
#
# Requires: git, with push access to origin.

set -euo pipefail

cd "$(dirname "$0")"

die() { echo "error: $*" >&2; exit 1; }

version="${1:-}"
[[ -n "$version" ]] || die "usage: $0 <version>   (e.g. $0 0.2.0)"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "version must look like X.Y.Z"
tag="v$version"

branch="$(git rev-parse --abbrev-ref HEAD)"
[[ "$branch" == "main" ]] || die "releases are made from 'main' (current: $branch)"
[[ -z "$(git status --porcelain)" ]] || die "working tree is not clean, commit or stash first"
git rev-parse -q --verify "refs/tags/$tag" >/dev/null && die "tag $tag already exists locally"

git fetch --quiet --tags origin main
git rev-parse -q --verify "refs/tags/$tag" >/dev/null && die "tag $tag already exists on origin"
[[ "$(git rev-parse HEAD)" == "$(git rev-parse origin/main)" ]] \
    || die "local main differs from origin/main, pull or push first"

current="$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml)"
echo "Releasing yatr $current -> $version"
read -r -p "Continue? [y/N] " answer
[[ "$answer" =~ ^[Yy]$ ]] || die "aborted"

# Bump version (skipped if pyproject.toml already has it, e.g. the first release)
if [[ "$current" != "$version" ]]; then
    sed -i.bak "s/^version = \".*\"/version = \"$version\"/" pyproject.toml && rm pyproject.toml.bak
    git add pyproject.toml
    git commit -m "Release $tag"
fi

# Tag and push
git tag -a "$tag" -m "Release $tag"
git push --atomic origin main "$tag"

repo_url="$(git remote get-url origin | sed -E 's#^git@github.com:#https://github.com/#; s#\.git$##')"
echo
echo "Released $tag"
echo "Install with: pip install git+$repo_url.git@$tag"
