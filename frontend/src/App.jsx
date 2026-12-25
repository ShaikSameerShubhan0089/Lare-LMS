import { lazy, Suspense } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./lib/auth.jsx";
import { accessGrant } from "./lib/api.js";
import AccessGate from "./pages/AccessGate.jsx";
import DriveAccessGate from "./pages/DriveAccessGate.jsx";
import Landing from "./pages/Landing.jsx";
import Login from "./pages/Login.jsx";
import RouteSeo from "./components/RouteSeo.jsx";
const SitePages = () => import("./pages/site/SitePages.jsx");
const ProductsPage = lazy(() => SitePages().then((m) => ({ default: m.ProductsPage })));
const ProgrammePage = lazy(() => SitePages().then((m) => ({ default: m.ProgrammePage })));
const AboutPage = lazy(() => SitePages().then((m) => ({ default: m.AboutPage })));
const LeadershipPage = lazy(() => SitePages().then((m) => ({ default: m.LeadershipPage })));
const LeaderProfilePage = lazy(() => SitePages().then((m) => ({ default: m.LeaderProfilePage })));
const PrivacyPages = () => import("./pages/site/Privacy.jsx");
const LearnPrivacyPage = lazy(() => PrivacyPages().then((m) => ({ default: m.LearnPrivacyPage })));
const HirePrivacyPage = lazy(() => PrivacyPages().then((m) => ({ default: m.HirePrivacyPage })));
const ConsentGate = lazy(() => import("./pages/Consent.jsx"));
const Register = lazy(() => import("./pages/Register.jsx"));
const ForgotPassword = lazy(() => import("./pages/ForgotPassword.jsx"));
const AttendDrive = lazy(() => import("./pages/AttendDrive.jsx"));
const Settings = lazy(() => import("./pages/Settings.jsx"));
const Dashboard = lazy(() => import("./pages/Dashboard.jsx"));
const MyLearning = lazy(() => import("./pages/MyLearning.jsx"));
const Achievements = lazy(() => import("./pages/Achievements.jsx"));
const ExamPortal = lazy(() => import("./pages/ExamPortal.jsx"));
const Drives = lazy(() => import("./pages/Drives.jsx"));
const SkillMap = lazy(() => import("./pages/SkillMap.jsx"));
const CodingPractice = lazy(() => import("./pages/CodingPractice.jsx"));
const Contests = lazy(() => import("./pages/Contests.jsx"));
const ContestStudio = lazy(() => import("./pages/ContestStudio.jsx"));
const CareerReadiness = lazy(() => import("./pages/CareerReadiness.jsx"));
const MatchedOpportunities = lazy(() => import("./pages/MatchedOpportunities.jsx"));
const KeepSharp = lazy(() => import("./pages/KeepSharp.jsx"));
const Wallet = lazy(() => import("./pages/Wallet.jsx"));
const Assignments = lazy(() => import("./pages/Assignments.jsx"));
const AssignmentStudio = lazy(() => import("./pages/AssignmentStudio.jsx"));
const AptitudeLadder = lazy(() => import("./pages/AptitudeLadder.jsx"));
const AptitudePractice = lazy(() => import("./pages/AptitudePractice.jsx"));
const Careers = lazy(() => import("./pages/Careers.jsx"));
const Innovation = lazy(() => import("./pages/Innovation.jsx"));
const Academics = lazy(() => import("./pages/Academics.jsx"));
const ExamPrep = lazy(() => import("./pages/ExamPrep.jsx"));
const SyllabusStudio = lazy(() => import("./pages/SyllabusStudio.jsx"));
const ResumeBuilder = lazy(() => import("./pages/ResumeBuilder.jsx"));
const InterviewPrep = lazy(() => import("./pages/InterviewPrep.jsx"));
const CompanyPrep = lazy(() => import("./pages/CompanyPrep.jsx"));
const Readiness = lazy(() => import("./pages/Readiness.jsx"));
const PlacementPrep = lazy(() => import("./pages/PlacementPrep.jsx"));
const Research = lazy(() => import("./pages/Research.jsx"));
const ResearchCell = lazy(() => import("./pages/ResearchCell.jsx"));
const League = lazy(() => import("./pages/League.jsx"));
const Accreditation = lazy(() => import("./pages/Accreditation.jsx"));
const WalletVerify = lazy(() => import("./pages/WalletVerify.jsx"));
const CertificateVerify = lazy(() => import("./pages/CertificateVerify.jsx"));
const AdaptiveDrill = lazy(() => import("./pages/AdaptiveDrill.jsx"));
const PeerMesh = lazy(() => import("./pages/PeerMesh.jsx"));
const Lessons = lazy(() => import("./pages/Lessons.jsx"));
const PracticeWorlds = lazy(() => import("./pages/PracticeWorlds.jsx"));
const LessonViewer = lazy(() => import("./pages/LessonViewer.jsx"));
const Notifications = lazy(() => import("./pages/Notifications.jsx"));
const Profile = lazy(() => import("./pages/Profile.jsx"));
const LearnProfile = lazy(() => import("./pages/LearnProfile.jsx"));
const RecruiterDrives = lazy(() => import("./pages/recruiter/RecruiterDrives.jsx"));
const DriveConsole = lazy(() => import("./pages/recruiter/DriveConsole.jsx"));
const QuestionBank = lazy(() => import("./pages/recruiter/QuestionBank.jsx"));
const DriveAccessCodes = lazy(() => import("./pages/recruiter/DriveAccessCodes.jsx"));
const Assessments = lazy(() => import("./pages/Assessments.jsx"));
const Certificates = lazy(() => import("./pages/Certificates.jsx"));
const Tutor = lazy(() => import("./pages/Tutor.jsx"));
const AdminConsole = lazy(() => import("./pages/admin/AdminConsole.jsx"));
const CurriculumStudio = lazy(() => import("./pages/admin/CurriculumStudio.jsx"));
const TrainerConsole = lazy(() => import("./pages/admin/TrainerConsole.jsx"));
const AccessCodes = lazy(() => import("./pages/admin/AccessCodes.jsx"));
const StudentHome = lazy(() => import("./pages/StudentHome.jsx"));
const RolesPermissions = lazy(() => import("./pages/admin/RolesPermissions.jsx"));
const UserManagement = lazy(() => import("./pages/admin/UserManagement.jsx"));
const ClassTeachers = lazy(() => import("./pages/admin/ClassTeachers.jsx"));
const AnalyticsExplorer = lazy(() => import("./pages/admin/AnalyticsExplorer.jsx"));
const PlacementAnalytics = lazy(() => import("./pages/admin/PlacementAnalytics.jsx"));
const AuditLog = lazy(() => import("./pages/admin/AuditLog.jsx"));
const ErasureRequests = lazy(() => import("./pages/admin/ErasureRequests.jsx"));
const CourseBuilder = lazy(() => import("./pages/admin/CourseBuilder.jsx"));
const ContentStudio = lazy(() => import("./pages/admin/ContentStudio.jsx"));
// Workshop & Event Management
const WemEvents = lazy(() => import("./pages/wem/Events.jsx"));
const WemHub = lazy(() => import("./pages/wem/EventHub.jsx"));
const WemManage = lazy(() => import("./pages/wem/Manage.jsx"));
const WemMessages = lazy(() => import("./pages/wem/Messages.jsx"));
const WemJoin = lazy(() => import("./pages/wem/Join.jsx"));
const WemCheckin = lazy(() => import("./pages/wem/Checkin.jsx"));
const WemQrScreen = lazy(() => import("./pages/wem/QrScreen.jsx"));
const WemStaff = lazy(() => import("./pages/wem/Staff.jsx"));
const WemIqac = lazy(() => import("./pages/wem/Iqac.jsx"));
const WemStudio = lazy(() => import("./pages/wem/Studio.jsx"));
const WemPosterEditor = lazy(() => import("./pages/wem/studio/Editor.jsx"));
const WemSignatures = lazy(() => import("./pages/wem/Signatures.jsx"));
const WemVerify = lazy(() => import("./pages/wem/Verify.jsx"));
const WemShowcase = lazy(() => import("./pages/wem/Showcase.jsx"));
const WemIdeas = lazy(() => import("./pages/wem/IdeaBank.jsx"));
const OutreachColleges = lazy(() => import("./pages/outreach/Colleges.jsx"));
const OutreachCollege = lazy(() => import("./pages/outreach/College.jsx"));
import { AppShell } from "./components/layout/AppShell.jsx";
import { useOutreach } from "./lib/outreach.js";

// Pages load on demand (code splitting): a student never downloads the recruiter
// or admin consoles, and the first page paints sooner.
function PageLoading() {
  return <div className="min-h-screen grid place-items-center text-slate-400">Loading…</div>;
}

// Auth guard. `product` selects which app shell wraps the page; `bare` renders
// without a shell (the app chooser). LMS and Drive never share a shell.
// `roles` restricts a page to those roles — hiding a link in the nav is not a
// guard, so staff pages must reject a student who types the URL directly.
function Protected({ children, product, bare, roles, skipGate }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  const outreach = useOutreach(product === "lms" ? user : null);
  if (loading)
    return <div className="min-h-screen grid place-items-center text-slate-400">Loading…</div>;
  // Separate logins per product — bounce to the matching one.
  if (!user) {
    // Come back here after signing in (e.g. a scanned check-in QR code).
    const next = encodeURIComponent(loc.pathname + loc.search);
    return <Navigate to={`${product === "drive" ? "/hire/login" : "/learn/login"}?next=${next}`} replace />;
  }
  // Privacy notice consent (DPDP Act): a student or candidate accepts the
  // current notice of their product before anything else. Staff are exempt.
  if (user.consent?.required && !user.consent.accepted)
    return <ConsentGate product={product === "drive" ? "drive" : "lms"} />;
  if (roles?.length && !(user.roles || []).some((r) => roles.includes(r)))
    return <Navigate to={product === "lms" ? "/lms" : "/drive"} replace />;
  // A college without an MOU uses only Workshops & Events; LARE outreach staff
  // with no other role start at their colleges.
  if (product === "lms" && !skipGate) {
    if (outreach?.outreach_only) return <Navigate to="/wem" replace />;
    const mine = user.roles || [];
    if (mine.length && mine.every((r) => r === "outreach")) return <Navigate to="/outreach" replace />;
  }
  // LMS Access Gate — a student must present their class Access ID this session
  // before entering the learning environment. Staff/admins are exempt.
  if (product === "lms" && !skipGate) {
    const isStudent = (user.roles || []).includes("student");
    const isStaff = (user.roles || []).some((r) => LMS_STAFF.includes(r));
    if (isStudent && !isStaff && !accessGrant.value)
      return <Navigate to="/lms/access-gate" replace />;
  }
  // Drive Access Gate — a candidate must present their Drive Access ID.
  if (product === "drive" && !skipGate) {
    const isStudent = (user.roles || []).includes("student");
    const isStaff = (user.roles || []).some((r) => DRIVE_STAFF.includes(r));
    if (isStudent && !isStaff && !accessGrant.value)
      return <Navigate to="/drive/access-gate" replace />;
  }
  if (bare) return children;
  return <AppShell product={product}>{children}</AppShell>;
}

// Staff role sets — the same ones the backend enforces on the matching routes.
const DRIVE_STAFF = ["super_admin", "company_admin", "recruiter", "college_admin"];
const LMS_STAFF = ["super_admin", "company_admin", "college_admin", "trainer", "content_manager"];
// Access IDs: college coordinators and the placement officer manage them;
// trainers can look up their sections' codes.
const ACCESS_ROLES = ["super_admin", "company_admin", "college_admin", "tpo", "trainer"];

// Platform administration (RBAC, and later the Super Admin portal). The backend
// enforces the actual capability via granular permissions; this is the coarse
// route gate on top of that.
const PLATFORM_ADMIN = ["super_admin", "company_admin"];
// Poster Studio: LARE and college staff, never students (each college sees only its own).
const STUDIO_ROLES = [...PLATFORM_ADMIN, "principal", "dean", "college_admin", "hod", "tpo", "faculty", "trainer", "outreach"];

const lms = (el) => <Protected product="lms">{el}</Protected>;
const lmsStaff = (el) => (
  <Protected product="lms" roles={LMS_STAFF}>{el}</Protected>
);
// People of the college: leadership create the roles under them (role ladder).
const PEOPLE_ADMIN = ["super_admin", "company_admin", "principal", "dean", "college_admin", "hod"];
const peopleAdmin = (el) => (
  <Protected product="lms" roles={PEOPLE_ADMIN}>{el}</Protected>
);
// Class teachers: staffers assign; faculty see their own classes; TPO views.
const CLASS_ROLES = [...PEOPLE_ADMIN, "faculty", "tpo"];
const classView = (el) => (
  <Protected product="lms" roles={CLASS_ROLES}>{el}</Protected>
);
const accessAdmin = (el) => (
  <Protected product="lms" roles={ACCESS_ROLES}>{el}</Protected>
);
const platformAdmin = (el) => (
  <Protected product="lms" roles={PLATFORM_ADMIN}>{el}</Protected>
);
// Institution analytics — leadership & academic roles. The backend clips every
// rollup to the caller's scope, so the same page serves each role's own view.
const ANALYTICS_ROLES = ["super_admin", "company_admin", "college_admin",
  "principal", "dean", "hod", "tpo", "faculty", "trainer"];
const analyticsView = (el) => (
  <Protected product="lms" roles={ANALYTICS_ROLES}>{el}</Protected>
);
// Content authoring — admins, trainers and faculty (backend enforces the
// academic.course.manage / lms.curriculum.manage permission).
const CONTENT_AUTHORS = ["super_admin", "company_admin", "college_admin", "trainer", "faculty", "hod"];
const contentAuthor = (el) => (
  <Protected product="lms" roles={CONTENT_AUTHORS}>{el}</Protected>
);
// Placement cell: readiness board, company packs, GD rooms, experience review.
const PLACEMENT_STAFF = ["super_admin", "company_admin", "college_admin", "tpo", "trainer", "faculty", "hod"];
const placementStaff = (el) => (
  <Protected product="lms" roles={PLACEMENT_STAFF}>{el}</Protected>
);
// Research guides review student papers and keep the venue list.
const RESEARCH_GUIDES = ["super_admin", "company_admin", "college_admin", "principal", "dean", "hod", "faculty", "trainer", "tpo"];
const researchGuide = (el) => (
  <Protected product="lms" roles={RESEARCH_GUIDES}>{el}</Protected>
);
// NAAC / NBA evidence: college leadership (backend needs college-level analytics).
const ACCREDITATION_ROLES = ["super_admin", "company_admin", "college_admin", "principal", "dean"];
const accreditationView = (el) => (
  <Protected product="lms" roles={ACCREDITATION_ROLES}>{el}</Protected>
);
const LEAGUE_ROLES = ["student", "super_admin", "company_admin", "college_admin", "trainer", "faculty", "hod", "tpo", "principal", "dean"];
const leagueView = (el) => (
  <Protected product="lms" roles={LEAGUE_ROLES}>{el}</Protected>
);
// Events have their own enrolment (roll-number claim), so they skip the class
// Access Gate; the backend checks each event role.
const wemPage = (el) => <Protected product="lms" skipGate>{el}</Protected>;
const wemBare = (el) => <Protected product="lms" skipGate bare>{el}</Protected>;
const drive = (el) => <Protected product="drive">{el}</Protected>;
const driveStaff = (el) => (
  <Protected product="drive" roles={DRIVE_STAFF}>{el}</Protected>
);

export default function App() {
  return (
    <Suspense fallback={<PageLoading />}>
    <RouteSeo />
    <Routes>
      {/* Public */}
      <Route path="/" element={<Landing />} />
      <Route path="/products" element={<ProductsPage />} />
      <Route path="/programme" element={<ProgrammePage />} />
      <Route path="/about" element={<AboutPage />} />
      <Route path="/leadership" element={<LeadershipPage />} />
      <Route path="/leadership/:slug" element={<LeaderProfilePage />} />
      <Route path="/privacy" element={<LearnPrivacyPage />} />
      <Route path="/hire/privacy" element={<HirePrivacyPage />} />
      {/* Separate logins per product (separate accounts). /login & /register keep
          working as the Learn defaults. */}
      <Route path="/login" element={<Login product="learn" />} />
      <Route path="/register" element={<Register product="learn" />} />
      <Route path="/learn/login" element={<Login product="learn" />} />
      <Route path="/learn/register" element={<Register product="learn" />} />
      <Route path="/hire/login" element={<Login product="hire" />} />
      <Route path="/hire/register" element={<Register product="hire" />} />
      <Route path="/forgot-password" element={<ForgotPassword />} />
      {/* Public, no-login Drive registration */}
      <Route path="/drive/attend" element={<AttendDrive />} />
      <Route path="/verify/wallet/:verifyId" element={<WalletVerify />} />
      <Route path="/verify/:verifyId" element={<CertificateVerify />} />
      <Route path="/wem/join/:code" element={<WemJoin />} />
      <Route path="/showcase" element={<WemShowcase />} />
      <Route path="/wem/verify" element={<WemVerify />} />
      <Route path="/wem/verify/:no" element={<WemVerify />} />

      {/* ================= Workshops & events (LARE Learn) ================= */}
      <Route path="/wem" element={wemPage(<WemEvents />)} />
      <Route path="/wem/ideas" element={wemPage(<WemIdeas />)} />
      <Route path="/wem/events/:id" element={wemPage(<WemHub />)} />
      <Route path="/wem/events/:id/manage" element={wemPage(<WemManage />)} />
      <Route path="/wem/messages" element={wemPage(<WemMessages />)} />
      <Route path="/wem/checkin" element={wemBare(<WemCheckin />)} />
      <Route path="/wem/sessions/:sid/screen" element={wemBare(<WemQrScreen />)} />
      <Route path="/wem/staff" element={<Protected product="lms" skipGate roles={[...PLATFORM_ADMIN, "principal", "dean", "college_admin", "hod"]}><WemStaff /></Protected>} />
      <Route path="/wem/iqac" element={wemPage(<WemIqac />)} />
      {/* Colleges without an MOU: LARE outreach staff, and each college's own people. */}
      <Route path="/outreach" element={wemPage(<OutreachColleges />)} />
      <Route path="/outreach/:id" element={wemPage(<OutreachCollege />)} />
      <Route path="/wem/studio" element={<Protected product="lms" skipGate roles={STUDIO_ROLES}><WemStudio /></Protected>} />
      <Route path="/wem/studio/posters/:id" element={<Protected product="lms" skipGate roles={STUDIO_ROLES}><WemPosterEditor /></Protected>} />
      <Route path="/wem/signatures" element={<Protected product="lms" skipGate roles={["super_admin"]}><WemSignatures /></Protected>} />

      {/* ================= LARE Learn (LMS) ================= */}
      {/* Access Gate — students validate their class Access ID before entry. */}
      <Route path="/lms/access-gate" element={<Protected product="lms" bare skipGate><AccessGate /></Protected>} />
      <Route path="/lms" element={lms(<Dashboard />)} />
      <Route path="/lms/roadmap" element={lms(<StudentHome />)} />
      <Route path="/lms/learning" element={lms(<MyLearning />)} />
      <Route path="/lms/assessments" element={lms(<Assessments />)} />
      <Route path="/lms/skill-map" element={lms(<SkillMap />)} />
      <Route path="/lms/practice" element={lms(<CodingPractice />)} />
      <Route path="/lms/contests" element={lms(<Contests />)} />
      <Route path="/lms/careers" element={lms(<CareerReadiness />)} />
      <Route path="/lms/keep-sharp" element={lms(<KeepSharp />)} />
      <Route path="/lms/wallet" element={lms(<Wallet />)} />
      <Route path="/lms/drill" element={lms(<AdaptiveDrill />)} />
      <Route path="/lms/mesh" element={lms(<PeerMesh />)} />
      <Route path="/lms/lessons" element={lms(<Lessons />)} />
      <Route path="/lms/lesson/:lid" element={lms(<LessonViewer />)} />
      <Route path="/lms/worlds" element={lms(<PracticeWorlds />)} />
      <Route path="/lms/achievements" element={lms(<Achievements />)} />
      <Route path="/lms/tutor" element={lms(<Tutor />)} />
      <Route path="/lms/certificates" element={lms(<Certificates />)} />
      <Route path="/lms/admin" element={lmsStaff(<AdminConsole />)} />
      <Route path="/lms/curriculum" element={lmsStaff(<CurriculumStudio />)} />
      <Route path="/lms/trainer" element={lmsStaff(<TrainerConsole />)} />
      <Route path="/lms/access-codes" element={accessAdmin(<AccessCodes />)} />
      <Route path="/lms/roles" element={platformAdmin(<RolesPermissions />)} />
      <Route path="/lms/users" element={peopleAdmin(<UserManagement />)} />
      <Route path="/lms/class-teachers" element={classView(<ClassTeachers />)} />
      <Route path="/lms/institution-analytics" element={analyticsView(<AnalyticsExplorer />)} />
      <Route path="/lms/placement" element={analyticsView(<PlacementAnalytics />)} />
      <Route path="/lms/audit" element={platformAdmin(<AuditLog />)} />
      <Route path="/lms/erasure" element={platformAdmin(<ErasureRequests />)} />
      <Route path="/lms/course-builder" element={contentAuthor(<CourseBuilder />)} />
      <Route path="/lms/assignment-studio" element={contentAuthor(<AssignmentStudio />)} />
      <Route path="/lms/contest-studio" element={contentAuthor(<ContestStudio />)} />
      <Route path="/lms/assignments" element={lms(<Assignments />)} />
      <Route path="/lms/aptitude" element={lms(<AptitudeLadder />)} />
      <Route path="/lms/aptitude-practice" element={lms(<AptitudePractice />)} />
      <Route path="/lms/offers" element={lms(<Careers />)} />
      <Route path="/lms/innovation" element={lms(<Innovation />)} />
      <Route path="/lms/academics" element={lms(<Academics />)} />
      <Route path="/lms/exam-prep" element={lms(<ExamPrep />)} />
      <Route path="/lms/resume" element={lms(<ResumeBuilder />)} />
      <Route path="/lms/interview-prep" element={lms(<InterviewPrep />)} />
      <Route path="/lms/company-prep" element={lms(<CompanyPrep />)} />
      <Route path="/lms/readiness" element={lms(<Readiness />)} />
      <Route path="/lms/placement-prep" element={placementStaff(<PlacementPrep />)} />
      <Route path="/lms/research" element={lms(<Research />)} />
      <Route path="/lms/research-cell" element={researchGuide(<ResearchCell />)} />
      <Route path="/lms/league" element={leagueView(<League />)} />
      <Route path="/lms/accreditation" element={accreditationView(<Accreditation />)} />
      <Route path="/lms/syllabus-studio" element={contentAuthor(<SyllabusStudio />)} />
      {/* Deep links to the individual studios still resolve; the nav uses Course Builder. */}
      <Route path="/lms/content-studio" element={contentAuthor(<ContentStudio />)} />
      <Route path="/lms/notifications" element={lms(<Notifications />)} />
      <Route path="/lms/profile" element={lms(<LearnProfile />)} />
      <Route path="/lms/settings" element={lms(<Settings />)} />

      {/* ================= LARE Hire (Drive) ================= */}
      {/* Access Gate — candidates validate their Drive Access ID before entry. */}
      <Route path="/drive/access-gate" element={<Protected product="drive" bare skipGate><DriveAccessGate /></Protected>} />
      <Route path="/drive" element={drive(<Drives />)} />
      <Route path="/drive/opportunities" element={drive(<MatchedOpportunities />)} />
      <Route path="/drive/test/:examId" element={drive(<ExamPortal />)} />
      <Route path="/drive/recruiter/drives" element={driveStaff(<RecruiterDrives />)} />
      <Route path="/drive/recruiter/drives/:id" element={driveStaff(<DriveConsole />)} />
      <Route path="/drive/recruiter/questions" element={driveStaff(<QuestionBank />)} />
      <Route path="/drive/recruiter/access-codes" element={driveStaff(<DriveAccessCodes />)} />
      <Route path="/drive/notifications" element={drive(<Notifications />)} />
      <Route path="/drive/profile" element={drive(<Profile />)} />
      <Route path="/drive/settings" element={drive(<Settings />)} />

      {/* Back-compat: the old chooser is gone — send to the home page. */}
      <Route path="/apps" element={<Navigate to="/" replace />} />
      <Route path="/app/*" element={<Navigate to="/" replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </Suspense>
  );
}
