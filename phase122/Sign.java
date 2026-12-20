import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.security.cert.X509Certificate;
import java.util.List;
import com.android.apksig.ApkSigner;
import com.android.apksig.ApkVerifier;

public class Sign {
    public static void main(String[] roles) throws Exception {
        var ks = KeyStore.getInstance("PKCS12");
        char[] password=Files.readString(Path.of("password")).strip().toCharArray();
        try(var in=new FileInputStream("demo.p12")) {ks.load(in,password);}
        var config=new ApkSigner.SignerConfig.Builder("lab",
            (PrivateKey) ks.getKey("lab",password),List.of((X509Certificate)ks.getCertificate("lab"))).build();
        for(String role:roles){
            File output = new File(role+".apk");
            new ApkSigner.Builder(List.of(config)).setInputApk(new File(role+".zip"))
                .setOutputApk(output).setMinSdkVersion(26)
                .setV1SigningEnabled(false).setV2SigningEnabled(true).setV3SigningEnabled(true).build().sign();
            var result=new ApkVerifier.Builder(output).setMinCheckedPlatformVersion(26).build().verify();
            if(!result.isVerified()||!result.isVerifiedUsingV2Scheme()||
               !result.getSignerCertificates().contains(ks.getCertificate("lab")))
                throw new IOException(result.getErrors().toString());
            System.out.println(role+" signature verified");
        }
    }
}
