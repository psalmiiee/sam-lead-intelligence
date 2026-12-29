# Tomorrow's Mailing - 7 Leads (Originally Pitchable)

**Prepared:** 2026-12-07  
**Assessment Date:** 2026-12-07 (all re-assessed today)  
**Status:** Ready to send - all drafts match current findings

---

## Lead Summary

### 1. Amici (ID 45) ⚠️ **No longer pitchable by filter (perf=62)**
- **Website:** https://amici-cafe.com/amici-at-the-falls/
- **Pitch:** Speed - LCP 8.5s (still slow on mobile)
- **Key Findings:** Slow LCP (high), missing alt text (10), unlabelled links (10), uncrawlable links (2)
- **Draft Subject:** "amici-cafe.com/amici-at-the-falls is slow to load"
- **Draft Body Length:** ~650 chars
- **Screenshot:** ✅ Available
- **Note:** Performance improved from 41→62 (above 50 threshold), but LCP is still 8.5s and site has accessibility issues worth mentioning

---

### 2. Max Wiley & Co. (ID 134) ✅ **Pitchable**
- **Website:** http://www.maxwileysolicitors.co.uk/ (HTTP - not HTTPS)
- **Pitch:** SSL + Mobile - Expired certificate, no mobile viewport
- **Key Findings:** No SSL cert (high), no viewport (high), low contrast (3), missing alt (4), no lang (1), no meta desc, slow LCP 2.6s (medium), unlabelled links (1)
- **Draft Subject:** "www.maxwileysolicitors.co.uk shows a 'Not secure' warning"
- **Draft Body Length:** ~750 chars
- **Screenshot:** ❌ (PageSpeed failed - site blocks Google test)
- **Draft matches approved template from lead 134 reference** ✅

---

### 3. Norfolk Hideaways (ID 137) ✅ **Pitchable**
- **Website:** https://www.norfolkhideaways.co.uk/
- **Pitch:** Speed + JS Errors - LCP 45.4s, JS errors breaking functionality
- **Key Findings:** JS errors (2) (high), slow LCP 45.4s (high), low contrast (42), no lang (1), unlabelled links (5), uncrawlable links (6)
- **Draft Subject:** "www.norfolkhideaways.co.uk is slow to load"
- **Draft Body Length:** ~700 chars
- **Screenshot:** ✅ Available

---

### 4. Crayford and Abbs Ltd (ID 145) ⚠️ **No longer pitchable by filter (perf=52)**
- **Website:** https://www.crayfordandabbsltd.co.uk/
- **Pitch:** Speed - Layout shift 0.758, LCP 19.2s
- **Key Findings:** Layout shift (high), slow LCP 19.2s (high), low contrast (3), unlabelled links (3), vague link text (3)
- **Draft Subject:** "www.crayfordandabbsltd.co.uk is slow to load"
- **Draft Body Length:** ~680 chars
- **Screenshot:** ✅ Available
- **Note:** Performance improved from 35→52 (above 50 threshold), but still has layout shift and slow LCP findings

---

### 5. Fast Lane (ID 151) ✅ **Pitchable**
- **Website:** https://www.fastlaneautoshop.co.uk/
- **Pitch:** Mobile + Speed - No viewport tag, JS errors, LCP 14.6s
- **Key Findings:** JS errors (3) (high), no viewport (high), slow LCP 14.6s (high), missing alt (19), uncrawlable links (4)
- **Draft Subject:** "www.fastlaneautoshop.co.uk is not built for phones"
- **Draft Body Length:** ~700 chars
- **Screenshot:** ✅ Available

---

### 6. The College of Optometrists (ID 171) ✅ **Pitchable**
- **Website:** https://www.college-optometrists.org/about
- **Pitch:** Speed - LCP 11.4s
- **Key Findings:** Slow LCP 11.4s (high), low contrast (1), unlabelled links (4)
- **Draft Subject:** "www.college-optometrists.org/about is slow to load"
- **Draft Body Length:** ~620 chars
- **Screenshot:** ✅ Available

---

### 7. Concordia Foundation (ID 176) ✅ **Pitchable**
- **Website:** https://www.concordiafoundation.com/
- **Pitch:** Mobile - No viewport tag (viewport missing)
- **Key Findings:** No viewport (high), layout shift 0.758 (high)
- **Draft Subject:** "www.concordiafoundation.com is not built for phones"
- **Draft Body Length:** ~680 chars
- **Screenshot:** ❌ (Site returned no PageSpeed data)
- **Note:** Performance=46 (below 50), viewport=0 (missing)

---

## Current Pitchable Status

| Lead | Pitchable by Filter? | Reason |
|------|---------------------|--------|
| Max Wiley & Co. | ✅ Yes | No SSL, no viewport |
| Norfolk Hideaways | ✅ Yes | perf=36 (<50) |
| Fast Lane | ✅ Yes | no viewport |
| The College of Optometrists | ✅ Yes | perf=30 (<50) |
| Concordia Foundation | ✅ Yes | perf=46 (<50), no viewport |
| **Amici** | ❌ No | perf=62 (≥50), has SSL, has viewport |
| **Crayford & Abbs** | ❌ No | perf=52 (≥50), has SSL, has viewport |

**5 of 7 leads still technically pitchable by the backend filter.**  
Amici and Crayford improved above the 50 threshold but still have measurable issues worth emailing about.

---

## Sending Instructions

1. **Open each lead in the browser:**
   ```
   http://127.0.0.1:8000/lead-detail.html?id=45
   http://127.0.0.1:8000/lead-detail.html?id=134
   ... etc
   ```

2. **Click "Open in Gmail"** - Opens a pre-filled Gmail compose tab

3. **Review the draft** - Each draft was regenerated today to match current findings

4. **Press Send in Gmail** - The tool never sends automatically

5. **Click "Mark Sent & Log"** - Updates status to "Contacted" and logs the activity

---

## Compliance

All drafts include:
- ✅ Sender name: **Samuel Ajayi**
- ✅ Sign-off: **Best,\nSam**
- ✅ Service description: **"various businesses and business organizations"**
- ✅ Physical address: **General Hospital, Omu-Aran 251103, Kwara, Nigeria**
- ✅ Opt-out: **Reply with "stop"**
- ✅ No automated sending - manual Send in Gmail only

---

## Records

- **Individual records:** `backend/resend_records/lead_XX_record.json`
- **Combined record:** `backend/resend_records/all_7_leads_resend.json`
- **This summary:** `backend/resend_records/MAILING_SUMMARY.md`

---

## Template Verification

All drafts now follow the approved house style from **Lead 134 (Max Wiley & Co.)**:
1. **Opening finding** - Name the site, say what browser/test showed, with real number
2. **Consequence** - Tied to business type (legal firm → trust/peace of mind)
3. **Second finding** - Introduced with "However, ..."
4. **Offer** - "I build and fix websites for various businesses and business organizations. Want me to send you two or three specific fixes? Free, no obligation either way."
5. **Sign-off** - "Best,\nSam"
6. **Footer** - Full name, address, opt-out via "stop"