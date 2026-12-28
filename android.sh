set -euo pipefail
root=$PWD
sudo apt-get update -qq
sudo apt-get install -y protobuf-compiler
export JAVA_HOME=$JAVA_HOME_17_X64
export ANDROID_NDK_HOME="$ANDROID_HOME/ndk/29.0.14206865"
if [[ ! -d "$ANDROID_NDK_HOME" ]]; then sdkmanager 'ndk;29.0.14206865'; fi
export LLVM_OBJCOPY="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-objcopy"
git init -q kotlin
git -C kotlin fetch --depth=1 https://github.com/matrix-org/matrix-rust-components-kotlin.git "$(jq -r .kotlin sources.json)"
git -C kotlin checkout -q FETCH_HEAD
pushd src/matrix-rust-sdk
rustup target add aarch64-linux-android
cargo install cargo-ndk --locked
popd
aar="$root/src/element-x-android/libraries/rustsdk/matrix-rust-sdk.aar"
bash kotlin/scripts/build.sh -r -p "$root/src/matrix-rust-sdk" -m sdk -t aarch64-linux-android -o "$aar"
cp "$aar" out/
pushd src/element-x-android
export JAVA_HOME=$JAVA_HOME_21_X64
./gradlew --no-daemon :features:login:impl:testDebugUnitTest :app:assembleFDroidDebug :app:assembleFDroidRelease
shopt -s globstar nullglob
files=(app/build/outputs/apk/**/release/*unsigned.apk)
[[ ${#files[@]} == 1 ]]
cp "${files[0]}" "$root/out/unsigned.apk"
cp app/build/outputs/apk/**/debug/*.apk "$root/out/"
