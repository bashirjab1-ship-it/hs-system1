name: Build Kivy APK

on:
  push:
    branches: [ main ]
  workflow_dispatch:

jobs:
  build:
    runs-on: ubuntu-22.04

    steps:
    - name: Checkout code
      uses: actions/checkout@v4

    - name: Set up Java 17
      uses: actions/setup-java@v4
      with:
        distribution: 'temurin'
        java-version: '17'

    - name: Set up Python
      uses: actions/setup-python@v5
      with:
        python-version: '3.10'

    - name: Install system dependencies
      run: |
        sudo apt-get update
        sudo apt-get install -y \
          git zip unzip openjdk-17-jdk \
          autoconf libtool pkg-config \
          zlib1g-dev libncurses5-dev libncursesw5-dev \
          libtinfo5 cmake libffi-dev libssl-dev

    - name: Install Buildozer & Dependencies
      run: |
        pip install --upgrade pip
        pip install buildozer "Cython<3.0" "setuptools<71.0.0"

    # ✅ التنظيف أولاً
    - name: Clean build cache
      run: |
        rm -rf .buildozer bin

    # ✅ ثم إنشاء sdkmanager بعد التنظيف مباشرة
    - name: Setup sdkmanager for Buildozer
      run: |
        SDK_ROOT=$HOME/.buildozer/android/platform/android-sdk
        mkdir -p $SDK_ROOT/cmdline-tools/latest/bin
        mkdir -p $SDK_ROOT/tools/bin

        if [ ! -f "$SDK_ROOT/cmdline-tools/latest/bin/sdkmanager" ]; then
          wget -q https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip -O /tmp/cmdline-tools.zip
          unzip -q /tmp/cmdline-tools.zip -d /tmp/cmdline-tools
          mv /tmp/cmdline-tools/cmdline-tools/* $SDK_ROOT/cmdline-tools/latest/
          rm -rf /tmp/cmdline-tools /tmp/cmdline-tools.zip
        fi

        ln -sf $SDK_ROOT/cmdline-tools/latest/bin/sdkmanager $SDK_ROOT/tools/bin/sdkmanager
        chmod +x $SDK_ROOT/tools/bin/sdkmanager

        yes | $SDK_ROOT/tools/bin/sdkmanager --sdk_root=$SDK_ROOT --licenses || true
        yes | $SDK_ROOT/tools/bin/sdkmanager --sdk_root=$SDK_ROOT "build-tools;34.0.0" "platforms;android-33" || true

    - name: Build APK
      run: |
        buildozer android debug
      env:
        ACTIONS_STEP_DEBUG: true

    - name: Upload APK artifact
      uses: actions/upload-artifact@v4
      with:
        name: apk
        path: bin/*.apk
