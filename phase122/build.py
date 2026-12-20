"""Build three independent USB demonstration APKs. Only project sources enter the APK."""
from pathlib import Path
import json,tempfile,zipfile,hashlib,shutil,subprocess,secrets,os
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
tools=Path(os.environ.get('TIFFIN_TOOLS',ROOT/'tools02')).resolve()
android=tools/'android-compile.jar'
aapt=tools/'aapt2.exe'
compiler=next((tools/'jadx/lib').glob('jadx-*-all.jar'))
image='eclipse-temurin:21-jdk-alpine'
roles={'customer':('Customer','#153E34','M9,26 H39 M13,24 C13,10 35,10 35,24 M24,14 V10 M13,32 H35'),
       'restaurant':('Kitchen','#AE401D','M12,12 H36 V36 H12 Z M17,19 H31 M17,25 H28 M17,31 H23'),
       'rider':('Rider','#16385A','M9,29 H34 L28,15 H23 M13,29 A4,4 0,1 0,21 29 A4,4 0,1 0,13 29 M30,29 A4,4 0,1 0,38 29 A4,4 0,1 0,30 29 M10,18 H19 V24 H10 Z')}
def run(*args):
    subprocess.run(list(map(str,args)),check=True)
def main():
    assert hashlib.sha256(android.read_bytes()).hexdigest()=='a2d84271c5f033b1d082741a02f37a2d043120c0c09e5854e97ece9c3bb11d31'
    out=ROOT/'Android-demo'
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        work=Path(folder)
        def java(*args):
            run('docker','run','--rm','--network','none','--cap-drop=ALL',
                '-v',str(work)+':/build','-v',str(compiler)+':/compiler.jar:ro',
                '-v',str(android)+':/android.jar:ro','-w','/build',image,*args)
        for source in ('Lane.java','Sign.java'):shutil.copyfile(HERE/source,work/source)
        (work/'password').write_text(secrets.token_hex(24))
        java('sh','-ec','''mkdir classes
javac -proc:none -source 8 -target 8 -classpath /android.jar -d classes Lane.java
jar cf app.jar -C classes .
java -cp /compiler.jar com.android.tools.r8.D8 --min-api 26 --lib /android.jar app.jar
javac -proc:none -classpath /compiler.jar Sign.java
keytool -genkeypair -alias lab -keyalg RSA -keysize 2048 -dname "CN=Tiffin Lane local study" -validity 3650 -keystore demo.p12 -storetype PKCS12 -storepass:file password''')
        for role,(name,color,icon) in roles.items():
            res=work/role/'res/drawable'
            res.mkdir(parents=True)
            (res/'mark.xml').write_text(f'''<vector xmlns:android="http://schemas.android.com/apk/res/android"
                android:width="48dp" android:height="48dp" android:viewportWidth="48" android:viewportHeight="48">
                <path android:fillColor="{color}" android:pathData="M24,1 A23,23 0,1 1,24 47 A23,23 0,1 1,24 1"/>
                <path android:strokeColor="#FFEDCE" android:strokeWidth="2.5" android:pathData="{icon}"/>
                </vector>''')
            manifest=work/role/'AndroidManifest.xml'
            permissions=''.join(f'<uses-permission android:name="android.permission.ACCESS_{p}_LOCATION"/>' for p in ['FINE','COARSE']) if role=='rider' else ''
            manifest.write_text(f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android"
                package="study.tiffin.{role}" android:versionCode="1" android:versionName="1.0">
                <uses-sdk android:minSdkVersion="26" android:targetSdkVersion="34"/>
                <uses-permission android:name="android.permission.INTERNET"/>{permissions}
                <application android:label="Tiffin {name}" android:allowBackup="false"
                    android:theme="@android:style/Theme.Material.Light.NoActionBar"
                    android:icon="@drawable/mark" android:usesCleartextTraffic="true">
                <activity android:name="study.tiffin.Lane" android:exported="true"
                    android:configChanges="orientation|screenSize|keyboardHidden">
                <intent-filter><action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/></intent-filter>
                </activity></application></manifest>''')
            target=work/(role+'.zip')
            run(aapt,'compile','--dir',res.parent,'-o',work/'res.zip')
            run(aapt,'link','-I',android,'--manifest',manifest,'-o',target,work/'res.zip')
            with zipfile.ZipFile(target,'a',compression=zipfile.ZIP_DEFLATED) as z:z.write(work/'classes.dex','classes.dex')
        java('java','-cp','.:/compiler.jar','Sign',*roles)
        out.mkdir(exist_ok=True)
        for role,(name,_,_) in roles.items():
            apk=work/(role+'.apk')
            manifest=subprocess.check_output([aapt,'dump','badging',apk],text=True)
            assert 'study.tiffin.'+role in manifest and 'study.tiffin.Lane' in manifest
            assert ('ACCESS_FINE_LOCATION' in manifest)==(role=='rider')
            with zipfile.ZipFile(apk) as z:
                assert z.testzip() is None and 'classes.dex' in z.namelist()
            shutil.copyfile(apk,out/('Tiffin-'+name+'.apk'))
        (out/'hashes.json').write_text(json.dumps({f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in out.glob('*.apk')},indent=2))
if __name__=='__main__':main()
