set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y protobuf-compiler
cargo install cargo-audit --locked
pushd src/matrix-rust-sdk
cargo test -p matrix-sdk --lib client_certificate | tee ../../out/tests.txt
grep -Eq 'test result: ok\. [1-9][0-9]* passed' ../../out/tests.txt
cargo check -p matrix-sdk-ffi
cargo audit
cp Cargo.lock ../../out/
