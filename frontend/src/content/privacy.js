/*
 * Privacy notices (Digital Personal Data Protection Act, 2023) for students on
 * LARE Learn and candidates on LARE Hire. Plain data, shown on the public pages
 * /privacy and /hire/privacy and in the consent screen.
 *
 * Changing what a notice says? Change its `version` here AND the matching
 * PRIVACY_NOTICE_VERSION_LEARN / _HIRE on the server, so everyone is asked again.
 */

export const PRIVACY_CONTACT = {
  role: "Grievance Officer, Lare Consulting and Technologies Pvt Ltd",
  email: "info.market@lareitcloudsolutions.com",
  address: "19-11-530/2, opp. Hosanna Ministries, Guntur, Andhra Pradesh 522007, India",
};

const WHO = "Lare Consulting and Technologies Pvt Ltd (“LARE”, “we”), 19-11-530/2, opp. Hosanna Ministries, Guntur, Andhra Pradesh 522007, India.";

const RIGHTS = {
  title: "Your rights",
  paras: [
    "You can ask us, at any time and free of charge, to:",
  ],
  list: [
    "tell you what personal data we hold about you and who we shared it with;",
    "correct or complete data that is wrong or out of date;",
    "erase your data. Ask from Settings → Privacy → Erase my data, or by email. We decide within 30 days. Erasing removes your name, contact details, profile, resume, files, messages and tutor chats and closes your account. Marks, attendance, test results and the record of a drive’s decisions stay, with nothing that identifies you. If a law requires us to keep something, we tell you what and why;",
    "nominate a person to act for you if you die or become unable to act;",
    "withdraw your consent. You can do this from Settings → Privacy or by email. Withdrawing is as easy as giving consent. It does not affect what was done before, but you will not be able to use the platform afterwards.",
  ],
};

const CONTACT = {
  title: "Questions and complaints",
  paras: [
    `Write to our ${PRIVACY_CONTACT.role} at [${PRIVACY_CONTACT.email}](mailto:${PRIVACY_CONTACT.email}), or by post to ${PRIVACY_CONTACT.address}. Say which product you use (LARE Learn or LARE Hire) and the email you sign in with. We reply within 7 working days and resolve complaints within 30 days.`,
    "If you are not satisfied with our answer, you can complain to the Data Protection Board of India.",
  ],
};

const CHANGES = (path) => ({
  title: "Changes to this notice",
  paras: [
    `When we change this notice, we show you the new version when you next sign in and ask for your consent again. The current version is always at ${path}.`,
  ],
});

export const NOTICE = {
  learn: {
    product: "LARE Learn",
    title: "Privacy notice for students",
    version: "2026-12-24",
    path: "/privacy",
    summary: "LARE Learn is the learning, practice and placement-preparation platform your college uses with LARE. This notice explains what personal data we collect about you, why, who sees it, how long we keep it and your rights.",
    agree: "I have read this privacy notice. I consent to LARE processing my personal data for the purposes it describes.",
    decline: "If you do not agree, you cannot use LARE Learn. Your college can tell you about other arrangements.",
    optional: [],
    sections: [
      {
        title: "Who we are",
        paras: [
          `${WHO} We run LARE Learn under an agreement with your college. Your college gives us your basic academic details (name, roll number, department, section, year) so that you can sign in to your class.`,
        ],
      },
      {
        title: "What we collect and why",
        table: {
          head: ["Data", "Why we use it"],
          rows: [
            ["Name, email, password (stored only as a secure hash), Google account if you sign in with Google", "To create your account and sign you in."],
            ["Roll number, college, department, section, year, CGPA, profile photo", "To place you in your class, show your progress to your teachers and match you to opportunities."],
            ["Learning activity: lessons, practice, assessment answers and scores, coding work, mock interviews and group-discussion transcripts, research and project work", "To teach, assess and give you feedback, and to show your progress to you and your teachers."],
            ["Resume details you enter: phone, location, links, education, experience, achievements", "To build your resume. You choose whether CGPA and aptitude scores show on it."],
            ["Messages to the AI tutor and text you submit to AI features", "To answer you and give feedback. See “AI features” below."],
            ["Workshops and events: phone, email, branch, attendance check-ins, team and project details, GitHub username if you give it, event photos", "To run the event, mark attendance, issue certificates and prepare the college’s NAAC / NBA activity files."],
            ["Technical data: IP address, browser, the actions you take (sign-ins, submissions)", "To keep the platform secure, prevent cheating and investigate problems."],
          ],
        },
        notes: [
          "We do not collect camera images, face data or audio recordings. In proctored tests we note browser events such as leaving the test tab or copy and paste. Voice answers in interview practice are turned into text by your browser; in Chrome, your browser sends the audio to Google to do this.",
        ],
      },
      {
        title: "AI features",
        paras: [
          "Some features use AI models run by Mistral AI, Google (Gemini) and Anthropic (Claude). When you use them, the text needed for the answer is sent to the provider: your question or answer, your code, interview transcripts, or the details of your project. We do not send your password. Providers process this text to give the answer, under their terms for business customers. AI feedback can be wrong; your teachers make the decisions that count.",
          "You can use LARE Learn without the AI tutor and AI feedback features.",
        ],
      },
      {
        title: "Who sees your data",
        list: [
          "Your college: the Principal, Dean, college administrators, your HOD, the teachers assigned to your class, the placement officer and IQAC, each only for their own college and department.",
          "LARE staff and trainers who run your programme, only as far as their work needs.",
          "Anyone with a certificate or wallet link you share: the verification page shows your name, the certificate or skills it proves and when it was issued.",
          "Our service providers, who process data only on our instructions: cloud hosting and file storage (Amazon Web Services), email delivery, SMS, and the AI providers above.",
          "Authorities, when the law requires it.",
        ],
        notes: [
          "Other colleges never see your data. Recruiters do not get your LARE Learn data. Recruitment drives on LARE Hire are separate, with their own notice. We do not sell your data and we do not use it for advertising.",
        ],
      },
      {
        title: "How long we keep it",
        paras: [
          "We keep your data while you use LARE Learn. If you do not sign in for 3 years, we erase it automatically: we delete it or remove what identifies you. Event records are anonymised 3 years after the event, unless your college must keep them longer for accreditation. Certificates you were issued stay verifiable unless you ask us to remove them.",
        ],
      },
      {
        title: "Students under 18",
        paras: [
          "If you are under 18, your parent or lawful guardian must give the consent. We do not track the behaviour of students under 18 for any purpose other than teaching and test integrity, and we never target them with advertising.",
        ],
      },
      { title: "How we protect it", paras: ["Data is encrypted in transit. Passwords are stored only as secure hashes. Each college’s data is kept separate, and staff see only their own college and department. Sensitive actions are recorded in an audit log."] },
      RIGHTS,
      CONTACT,
      CHANGES("/privacy"),
    ],
  },

  hire: {
    product: "LARE Hire",
    title: "Privacy notice for drive candidates",
    version: "2026-12-24",
    path: "/hire/privacy",
    summary: "LARE Hire runs recruitment drives: registration, online tests, interviews and results. This notice explains what personal data we collect about you as a candidate, why, who sees it, how long we keep it and your rights.",
    agree: "I have read this privacy notice. I consent to LARE processing my personal data for this recruitment drive as it describes, including the monitoring of my test session.",
    decline: "If you do not agree, you cannot take part in the drive on LARE Hire. Ask the drive coordinator about other arrangements.",
    optional: [],
    sections: [
      {
        title: "Who we are",
        paras: [
          `${WHO} We run recruitment drives for employers. The employer decides whom to hire. LARE Hire is separate from LARE Learn: drive data is not taken from or given to LARE Learn.`,
        ],
      },
      {
        title: "What we collect and why",
        table: {
          head: ["Data", "Why we use it"],
          rows: [
            ["Name, email, phone, roll number, branch, CGPA, education, skills, projects, resume, photo", "To register you, check eligibility for the drive and contact you about it."],
            ["Test answers, code, scores and time taken", "To assess you for the role."],
            ["Test monitoring: when you leave the test tab, exit fullscreen, refresh, right-click, copy or paste, with the time", "To keep the test fair. Too many events can end the test automatically, and recruiters can review them."],
            ["Interview ratings, remarks and the hiring decision", "To decide on your application and tell you the result."],
            ["Technical data: IP address, browser, sign-in and test actions", "To keep the drive secure and investigate problems."],
          ],
        },
        notes: [
          "We do not use your camera or microphone and we do not collect face data.",
        ],
      },
      {
        title: "AI features",
        paras: [
          "Recruiters may use AI models (Mistral AI, Google Gemini or Anthropic Claude) to read resumes and to rank candidates against the role. For this, your resume text and profile (including your name and contact details) are sent to the provider. AI output only helps recruiters; a person makes every hiring decision.",
        ],
      },
      {
        title: "Who sees your data",
        list: [
          "LARE recruitment staff, and the recruiters and interviewers assigned to the drive you registered for. Recruiters cannot see candidates of drives they are not assigned to.",
          "The employer, for candidates who are shortlisted or selected: your profile, scores and interview results.",
          "Anyone with an offer verification link: the company, role and status (not your name).",
          "Our service providers, who process data only on our instructions: cloud hosting and file storage (Amazon Web Services), email delivery, SMS, and the AI providers above.",
          "Authorities, when the law requires it.",
        ],
        notes: ["We do not sell your data and we do not use it for advertising."],
      },
      {
        title: "How long we keep it",
        paras: [
          "We keep drive data so employers can answer questions about their selection and you can be considered again. If you do not sign in for 2 years, we erase it automatically: we delete it or remove what identifies you. If you are selected, the employer keeps your data under its own policy.",
        ],
      },
      {
        title: "Candidates under 18",
        paras: ["If you are under 18, your parent or lawful guardian must give the consent."],
      },
      { title: "How we protect it", paras: ["Data is encrypted in transit. Passwords are stored only as secure hashes. Access is limited to the people running the drive, and their actions are recorded in an audit log."] },
      RIGHTS,
      CONTACT,
      CHANGES("/hire/privacy"),
    ],
  },
};
