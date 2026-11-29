#!/bin/sh
# Downloads the exact analyser versions used in the study from Maven Central and checks their SHA-256.
set -e
cd "$(dirname "$0")"
M=https://repo1.maven.org/maven2
get() { [ -f "$1" ] || curl -fsSL -o "$1" "$M/$2"; echo "$3  $1" | shasum -a 256 -c -; }
get detekt-cli-1.23.8-all.jar        io/gitlab/arturbosch/detekt/detekt-cli/1.23.8/detekt-cli-1.23.8-all.jar 3afe89a11120303c73c9bdda3d8fe558dd9070a6937d27819ddc04b275381245
get compose-rules-detekt-0.4.22.jar  io/nlopez/compose/rules/detekt/0.4.22/detekt-0.4.22.jar               437dd7d8731b13fb274099e8058dae6640f312165ed53171d50927e6c3d2468b
get compose-rules-common-0.4.22.jar  io/nlopez/compose/rules/common/0.4.22/common-0.4.22.jar               00a38c838b53209ea6be44d51a07edb02eacdb6cd523676125d021a5087ca11c
