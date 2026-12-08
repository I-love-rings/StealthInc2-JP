// Stealth Inc 2: A Game of Clones 日本語化パッチ インストーラ
// .NET Framework 4 の csc.exe でビルド（外部ライブラリ不要）。
//
// 利用者の PC にある data\strings\eng_gbr.str（英語）を読み、patch_data\strings_ja.tsv の訳文で置き換えた
// 日本語版の eng_gbr.str を書き出す。フォント 4 つを日本語フォント（BIZ UDPGothic 改変版）に差し替える。
// 元のファイルは *.orig として残すので、アンインストールで元に戻せる。
// 組み立て方は tools/build_patch.py と同じ（そちらの説明を参照）。
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;

static class Program
{
    const string TITLE = "Stealth Inc 2: A Game of Clones 日本語化パッチ";
    const string EXE = "game.exe";
    static readonly string STR = Path.Combine("data", "strings", "eng_gbr.str");
    static readonly string[][] FONTS = {
        new[] { "Russo_One.ttf", "BIZUDPGothicSI2JP-Bold.ttf" },
        new[] { "orbitron-black.ttf", "BIZUDPGothicSI2JP-Bold.ttf" },
        new[] { "gothicb.ttf", "BIZUDPGothicSI2JP-Bold.ttf" },
        new[] { "profontwindows.ttf", "BIZUDPGothicSI2JP-Regular.ttf" },
    };
    static readonly HashSet<string> RAW_KEYS = new HashSet<string> { "ALL_CHARS_STRING", "CHARS_SPECIAL_PC" };
    const char NBSP = ' ';

    static int Main(string[] args)
    {
        Console.OutputEncoding = Encoding.UTF8;
        Console.WriteLine(TITLE);
        Console.WriteLine(new string('-', 60));
        bool uninstall = args.Any(a => a == "/u" || a == "-u" || a == "--uninstall");
        bool quiet = args.Any(a => a == "/q" || a == "-q");
        string gameArg = args.FirstOrDefault(a => !a.StartsWith("/") && !a.StartsWith("-"));
        try
        {
            string game = FindGame(gameArg, quiet);
            if (game == null) { Pause(quiet); return 1; }
            Console.WriteLine("ゲームフォルダ: " + game);
            if (!uninstall && !quiet)
            {
                Console.WriteLine();
                Console.WriteLine("  1) 日本語化する（再インストールも同じ）");
                Console.WriteLine("  2) 元に戻す（アンインストール）");
                Console.Write("番号を入力して Enter: ");
                string s = (Console.ReadLine() ?? "").Trim();
                if (s == "2") uninstall = true;
                else if (s != "1") { Console.WriteLine("中止しました。"); Pause(quiet); return 1; }
            }
            if (GameRunning(game))
                throw new Exception("ゲームが起動中です。終了してから実行してください。");
            if (uninstall)
                Console.WriteLine(Uninstall(game) ? "元に戻しました。" : "日本語化は適用されていません。");
            else
            {
                Install(game);
                Console.WriteLine();
                Console.WriteLine("日本語化が完了しました。ゲームを起動してください。");
                Console.WriteLine("（英語の文章を日本語に置き換えています。ゲームの言語設定は英語のままにしてください）");
            }
            Pause(quiet);
            return 0;
        }
        catch (Exception ex)
        {
            Console.WriteLine();
            Console.WriteLine("エラー: " + ex.Message);
            Pause(quiet);
            return 2;
        }
    }

    static void Pause(bool quiet)
    {
        if (quiet) return;
        Console.WriteLine("Enter キーで終了します。");
        Console.ReadLine();
    }

    static string HereDir() { return AppDomain.CurrentDomain.BaseDirectory; }

    static bool IsGame(string dir)
    {
        return !string.IsNullOrEmpty(dir) && File.Exists(Path.Combine(dir, EXE))
            && (File.Exists(Path.Combine(dir, STR)) || File.Exists(Path.Combine(dir, STR) + ".orig"));
    }

    static string FindGame(string arg, bool quiet)
    {
        var cands = new List<string> { arg, HereDir(), Path.GetDirectoryName(HereDir().TrimEnd('\\')) };
        foreach (var d in new[] { "C", "D", "E", "F", "G" })
            cands.Add(d + @":\Amazon Games\Library\Stealth Inc 2 - A Game of Clones");
        foreach (var c in cands)
            if (IsGame(c)) return Path.GetFullPath(c);
        if (quiet) { Console.WriteLine("ゲームフォルダが見つかりません。"); return null; }
        Console.WriteLine("ゲームフォルダ（game.exe と data フォルダがあるフォルダ）が見つかりませんでした。");
        Console.Write("フォルダのパスを入力して Enter: ");
        string p = (Console.ReadLine() ?? "").Trim().Trim('"');
        if (IsGame(p)) return Path.GetFullPath(p);
        Console.WriteLine("game.exe / data\\strings\\eng_gbr.str が見つかりません: " + p);
        return null;
    }

    static bool GameRunning(string game)
    {
        string exe = Path.GetFullPath(Path.Combine(game, EXE));
        foreach (var p in Process.GetProcessesByName("game"))
        {
            try
            {
                if (string.Equals(Path.GetFullPath(p.MainModule.FileName), exe, StringComparison.OrdinalIgnoreCase))
                    return true;
            }
            catch { return true; }  // 調べられないときは念のため起動中とみなす
        }
        return false;
    }

    // ------------------------------------------------------------ .str の読み書き
    class StrFile
    {
        public List<KeyValuePair<string, string>> Entries = new List<KeyValuePair<string, string>>();
        public string Trailer = "";
    }

    static string ReadChars(byte[] d, ref int o)
    {
        int n = BitConverter.ToInt32(d, o); o += 4;
        if (n < 0 || o + 4L * n > d.Length) throw new Exception("文字列ファイルの形式が違います。");
        var sb = new StringBuilder(n);
        for (int i = 0; i < n; i++) { sb.Append(char.ConvertFromUtf32(BitConverter.ToInt32(d, o))); o += 4; }
        return sb.ToString();
    }

    static StrFile ReadStr(string path)
    {
        byte[] d = File.ReadAllBytes(path);
        var f = new StrFile();
        int o = 0;
        int n = BitConverter.ToInt32(d, o); o += 4;
        if (n <= 0 || n > 100000) throw new Exception("文字列ファイルの形式が違います。");
        for (int i = 0; i < n; i++)
        {
            int kl = BitConverter.ToInt32(d, o); o += 4;
            if (kl <= 0 || o + kl > d.Length) throw new Exception("文字列ファイルの形式が違います。");
            string k = Encoding.ASCII.GetString(d, o, kl); o += kl;
            f.Entries.Add(new KeyValuePair<string, string>(k, ReadChars(d, ref o)));
        }
        f.Trailer = ReadChars(d, ref o);
        if (o != d.Length) throw new Exception("文字列ファイルの形式が違います。");
        return f;
    }

    static int[] CodePoints(string s)
    {
        var r = new List<int>();
        for (int i = 0; i < s.Length; i++)
        {
            int c = char.ConvertToUtf32(s, i);
            if (char.IsHighSurrogate(s[i])) i++;
            r.Add(c);
        }
        return r.ToArray();
    }

    static void WriteChars(BinaryWriter w, string s)
    {
        var cps = CodePoints(s);
        w.Write(cps.Length);
        foreach (var c in cps) w.Write(c);
    }

    static void WriteStr(string path, StrFile f)
    {
        using (var fs = new FileStream(path, FileMode.Create, FileAccess.Write))
        using (var w = new BinaryWriter(fs))
        {
            w.Write(f.Entries.Count);
            foreach (var e in f.Entries)
            {
                byte[] kb = Encoding.ASCII.GetBytes(e.Key);
                w.Write(kb.Length);
                w.Write(kb);
                WriteChars(w, e.Value);
            }
            WriteChars(w, f.Trailer);
        }
    }

    // ------------------------------------------------------------ 訳文
    static string Unescape(string s)
    {
        var sb = new StringBuilder();
        for (int i = 0; i < s.Length; i++)
        {
            if (s[i] == '\\' && i + 1 < s.Length)
            {
                char n = s[++i];
                sb.Append(n == 'n' ? '\n' : n == 't' ? '\t' : n == 'r' ? '\r' : n);
            }
            else sb.Append(s[i]);
        }
        return sb.ToString();
    }

    static Dictionary<string, string> LoadTsv()
    {
        string path = Path.Combine(HereDir(), "patch_data", "strings_ja.tsv");
        if (!File.Exists(path))
            throw new Exception("patch_data\\strings_ja.tsv が見つかりません。zip を全て展開してください。");
        var d = new Dictionary<string, string>();
        foreach (var line in File.ReadAllLines(path, new UTF8Encoding(false)))
        {
            if (line.Length == 0 || line.StartsWith("#")) continue;
            int t = line.IndexOf('\t');
            if (t <= 0) continue;
            d[line.Substring(0, t)] = Unescape(line.Substring(t + 1));
        }
        return d;
    }

    // 訳さない英語の文字列：日本語版フォントは半角スペースの幅が 0 なので、見える空白（NBSP）を足す
    static string EnglishValue(string key, string v)
    {
        if (key.StartsWith("PROJECTION")) return v.Replace(' ', NBSP);
        return v.Replace(" ", NBSP + " ");
    }

    static StrFile Assemble(StrFile src, Dictionary<string, string> ja)
    {
        var r = new StrFile();
        foreach (var e in src.Entries)
        {
            string v = RAW_KEYS.Contains(e.Key) ? e.Value
                     : ja.ContainsKey(e.Key) ? ja[e.Key] : EnglishValue(e.Key, e.Value);
            r.Entries.Add(new KeyValuePair<string, string>(e.Key, v));
        }
        // 使う文字の一覧（出てきた順）。フォントの字形はこの一覧から作られる
        var used = new List<int>();
        var seen = new HashSet<int>();
        foreach (var e in r.Entries)
        {
            if (RAW_KEYS.Contains(e.Key)) continue;
            foreach (int c in CodePoints(e.Value))
                if (seen.Add(c)) used.Add(c);
        }
        for (int i = 0; i < r.Entries.Count; i++)
        {
            if (r.Entries[i].Key != "ALL_CHARS_STRING") continue;
            string all = r.Entries[i].Value;
            r.Entries[i] = new KeyValuePair<string, string>("ALL_CHARS_STRING", all + Missing(all, used));
        }
        r.Trailer = src.Trailer + Missing(src.Trailer, used);
        return r;
    }

    static string Missing(string have, List<int> used)
    {
        var h = new HashSet<int>(CodePoints(have));
        var sb = new StringBuilder();
        foreach (int c in used)
            if (!h.Contains(c)) sb.Append(char.ConvertFromUtf32(c));
        return sb.ToString();
    }

    static bool LooksPatched(StrFile f)
    {
        // 日本語版は空白が NBSP になっている
        return f.Entries.Any(e => !RAW_KEYS.Contains(e.Key) && e.Value.IndexOf(NBSP + " ", StringComparison.Ordinal) >= 0)
            || f.Entries.Any(e => !RAW_KEYS.Contains(e.Key) && e.Value.Any(c => c >= '぀' && c <= 'ヿ'));
    }

    // ------------------------------------------------------------ インストール
    static void Install(string game)
    {
        var ja = LoadTsv();
        string str = Path.Combine(game, STR);
        string backup = str + ".orig";
        StrFile src;
        if (File.Exists(backup))
        {
            Console.WriteLine("eng_gbr.str.orig（元のファイル）を読み込んでいます…");
            src = ReadStr(backup);
        }
        else
        {
            Console.WriteLine("eng_gbr.str を読み込んでいます…");
            src = ReadStr(str);
            if (LooksPatched(src))
                throw new Exception("eng_gbr.str はすでに書き換えられていますが、元のファイル（.orig）がありません。\n"
                    + "Amazon Games アプリでゲームを修復してから、もう一度実行してください。");
            File.Copy(str, backup);
            Console.WriteLine("元の eng_gbr.str を eng_gbr.str.orig として残しました。");
        }
        if (!src.Entries.Any(e => e.Key == "ALL_CHARS_STRING"))
            throw new Exception("eng_gbr.str の形式が想定と違います（対応していない版の可能性があります）。");
        int hit = src.Entries.Count(e => ja.ContainsKey(e.Key));
        if (hit < ja.Count / 2)
            throw new Exception("eng_gbr.str の項目が訳文と合いません（対応していない版の可能性があります）。");

        var dst = Assemble(src, ja);
        string tmp = str + ".tmp";
        WriteStr(tmp, dst);
        ReadStr(tmp);  // 書いたものが読めるか確かめる
        File.Copy(tmp, str, true);
        File.Delete(tmp);
        Console.WriteLine("文字列: " + hit + " 項目を日本語にしました。");

        foreach (var pair in FONTS)
        {
            string target = Path.Combine(game, "data", "fonts", pair[0]);
            string font = Path.Combine(HereDir(), "patch_data", "fonts", pair[1]);
            if (!File.Exists(font)) throw new Exception("patch_data\\fonts\\" + pair[1] + " が見つかりません。");
            if (File.Exists(target) && !File.Exists(target + ".orig")) File.Copy(target, target + ".orig");
            File.Copy(font, target, true);
        }
        Console.WriteLine("フォント: " + FONTS.Length + " 個を日本語フォントに差し替えました。");
    }

    static bool Uninstall(string game)
    {
        bool any = false;
        var files = new List<string> { Path.Combine(game, STR) };
        foreach (var pair in FONTS) files.Add(Path.Combine(game, "data", "fonts", pair[0]));
        foreach (var f in files)
        {
            if (!File.Exists(f + ".orig")) continue;
            File.Copy(f + ".orig", f, true);
            File.Delete(f + ".orig");
            any = true;
        }
        return any;
    }
}
