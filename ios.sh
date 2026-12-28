set -euo pipefail
root=$PWD
brew install protobuf xcodegen sourcery swiftgen
pushd src/matrix-rust-sdk
rustup target add aarch64-apple-ios-sim aarch64-apple-ios
popd
pushd src/element-x-ios
swift run tools build-sdk --target aarch64-apple-ios-sim --target aarch64-apple-ios
test -L matrix-rust-components-swift
xcodebuild -project ElementX.xcodeproj -scheme ElementX -destination 'generic/platform=iOS' -derivedDataPath "$RUNNER_TEMP/app" CODE_SIGNING_ALLOWED=NO build
swift run tools ci run-tests --scheme UnitTests --test-name ClientCertificateSettingsScreenViewModelTests
ditto -c -k --keepParent "$RUNNER_TEMP/app/Build/Products/Debug-iphoneos/ElementX.app" "$root/out/unsigned-ios.zip"
