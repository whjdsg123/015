from datetime import datetime
import hashlib
from app import db
from app.models import Outcome, OutcomeAttachment, User, Meeting, MeetingParticipant
from flask import current_app


class OutcomeService:
    @staticmethod
    def is_valid_participant(user, meeting_id=None, meeting=None):
        if meeting_id:
            meeting = Meeting.query.get(meeting_id)
        if not meeting:
            return False, '会议不存在'
        
        if meeting.creator_id == user.id:
            return True, '会议创建者'
        
        if meeting.secretary_id == user.id:
            return True, '会议秘书'
        
        participant = MeetingParticipant.query.filter_by(
            meeting_id=meeting.id,
            user_id=user.id
        ).first()
        
        if participant and participant.status in [
            MeetingParticipant.STATUS_ACCEPTED,
            MeetingParticipant.STATUS_TENTATIVE
        ]:
            return True, f'参会人 ({participant.get_role_display()})'
        
        return False, '您不是该会议的参会人，无法提交成果'

    @staticmethod
    def create_outcome(data, submitter, meeting=None):
        meeting_id = meeting.id if meeting else data.get('meeting_id')
        
        if meeting_id:
            is_valid, message = OutcomeService.is_valid_participant(submitter, meeting_id=meeting_id)
            if not is_valid:
                return None, message
        
        outcome = Outcome(
            meeting_id=meeting_id,
            submitter_id=submitter.id,
            title=data.get('title'),
            description=data.get('description'),
            content=data.get('content'),
            outcome_type=data.get('outcome_type', 'other'),
            keywords=data.get('keywords'),
            status=Outcome.STATUS_DRAFT
        )
        
        db.session.add(outcome)
        db.session.commit()
        
        return outcome, '成果创建成功'

    @staticmethod
    def submit_outcome(outcome):
        if outcome.status != Outcome.STATUS_DRAFT:
            return False, '只有草稿状态可以提交'
        
        if outcome.meeting_id:
            submitter = User.query.get(outcome.submitter_id)
            if submitter:
                is_valid, message = OutcomeService.is_valid_participant(
                    submitter, meeting_id=outcome.meeting_id
                )
                if not is_valid:
                    return False, message
        
        outcome.status = Outcome.STATUS_SUBMITTED
        db.session.commit()
        
        return True, '成果已提交'

    @staticmethod
    def check_similarity(outcome, threshold=None):
        if threshold is None:
            threshold = current_app.config.get('SIMILARITY_THRESHOLD', 0.85)
        
        existing_outcomes = Outcome.query.filter(
            Outcome.id != outcome.id,
            Outcome.status.in_([
                Outcome.STATUS_APPROVED, 
                Outcome.STATUS_ARCHIVED,
                Outcome.STATUS_PENDING_REVIEW
            ])
        ).all()
        
        highest_score = 0
        most_similar = None
        
        for existing in existing_outcomes:
            score = OutcomeService._calculate_similarity(outcome, existing)
            if score > highest_score:
                highest_score = score
                most_similar = existing
        
        outcome.similarity_score = highest_score
        
        if highest_score >= threshold:
            outcome.status = Outcome.STATUS_SIMILAR
            outcome.similar_outcome_id = most_similar.id if most_similar else None
            outcome.similar_reason = f'查重发现相似内容，相似度: {highest_score:.2f}'
        else:
            outcome.status = Outcome.STATUS_PENDING_REVIEW
        
        db.session.commit()
        
        return highest_score >= threshold, highest_score, most_similar

    @staticmethod
    def _calculate_similarity(outcome1, outcome2):
        if not outcome1.content or not outcome2.content:
            return 0.0
        
        score = 0.0
        total_weight = 0
        
        if outcome1.title and outcome2.title:
            title_score = OutcomeService._text_similarity(outcome1.title, outcome2.title)
            score += title_score * 0.3
            total_weight += 0.3
        
        if outcome1.content and outcome2.content:
            content_score = OutcomeService._text_similarity(outcome1.content, outcome2.content)
            score += content_score * 0.5
            total_weight += 0.5
        
        if outcome1.keywords and outcome2.keywords:
            keyword_score = OutcomeService._keyword_similarity(outcome1.keywords, outcome2.keywords)
            score += keyword_score * 0.2
            total_weight += 0.2
        
        if total_weight > 0:
            score = score / total_weight
        
        return score

    @staticmethod
    def _text_similarity(text1, text2):
        if not text1 or not text2:
            return 0.0
        
        hash1 = hashlib.md5(text1.encode()).hexdigest()
        hash2 = hashlib.md5(text2.encode()).hexdigest()
        
        if hash1 == hash2:
            return 1.0
        
        words1 = set(text1.lower().split())
        words2 = set(text2.lower().split())
        
        if not words1 or not words2:
            return 0.0
        
        common = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(common) / len(union)

    @staticmethod
    def _keyword_similarity(keywords1, keywords2):
        if not keywords1 or not keywords2:
            return 0.0
        
        kws1 = set(kw.strip().lower() for kw in keywords1.split(','))
        kws2 = set(kw.strip().lower() for kw in keywords2.split(','))
        
        if not kws1 or not kws2:
            return 0.0
        
        common = kws1.intersection(kws2)
        union = kws1.union(kws2)
        
        return len(common) / len(union)

    @staticmethod
    def review_outcome(outcome, action, comments, reviewer):
        if outcome.status == Outcome.STATUS_SIMILAR:
            if action == 'approve':
                outcome.status = Outcome.STATUS_PENDING_REVIEW
            elif action == 'reject':
                outcome.status = Outcome.STATUS_REJECTED
            else:
                return False, '无效的操作'
            
            outcome.reviewer_id = reviewer.id
            outcome.reviewed_at = datetime.utcnow()
            outcome.review_comments = comments
            db.session.commit()
            return True, f'成果已{outcome.get_status_display()}'
        
        if outcome.status != Outcome.STATUS_PENDING_REVIEW:
            return False, '当前状态不允许审核'
        
        if action == 'approve':
            outcome.status = Outcome.STATUS_APPROVED
        elif action == 'reject':
            outcome.status = Outcome.STATUS_REJECTED
        else:
            return False, '无效的操作'
        
        outcome.reviewer_id = reviewer.id
        outcome.reviewed_at = datetime.utcnow()
        outcome.review_comments = comments
        
        db.session.commit()
        return True, f'成果已{outcome.get_status_display()}'

    @staticmethod
    def archive_outcome(outcome):
        if outcome.status != Outcome.STATUS_APPROVED:
            return False, '只有已通过的成果可以入库'
        
        outcome.status = Outcome.STATUS_ARCHIVED
        db.session.commit()
        
        return True, '成果已入库'

    @staticmethod
    def get_user_outcomes(user, status=None):
        query = Outcome.query.filter_by(submitter_id=user.id)
        if status:
            query = query.filter_by(status=status)
        return query.order_by(Outcome.created_at.desc()).all()

    @staticmethod
    def get_outcomes_for_review(user=None):
        query = Outcome.query.filter(
            Outcome.status.in_([
                Outcome.STATUS_PENDING_REVIEW,
                Outcome.STATUS_SIMILAR
            ])
        )
        return query.order_by(Outcome.created_at).all()

    @staticmethod
    def get_archived_outcomes(meeting_id=None, outcome_type=None):
        query = Outcome.query.filter_by(status=Outcome.STATUS_ARCHIVED)
        
        if meeting_id:
            query = query.filter_by(meeting_id=meeting_id)
        if outcome_type:
            query = query.filter_by(outcome_type=outcome_type)
        
        return query.order_by(Outcome.created_at.desc()).all()

    @staticmethod
    def add_attachment(outcome, attachment_data):
        attachment = OutcomeAttachment(
            outcome_id=outcome.id,
            filename=attachment_data.get('filename'),
            original_filename=attachment_data.get('original_filename'),
            file_path=attachment_data.get('file_path'),
            file_size=attachment_data.get('file_size'),
            file_type=attachment_data.get('file_type')
        )
        
        db.session.add(attachment)
        db.session.commit()
        
        return attachment
