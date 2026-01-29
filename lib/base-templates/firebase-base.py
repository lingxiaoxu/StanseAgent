import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime
import json
import traceback

# Firebase Configuration
PROJECT_ID = "stanseproject"
FIREBASE_CREDENTIALS_PATH = '/home/user/.firebase_credentials.json'

# Firebase imports with error handling
try:
    import firebase_admin
    from firebase_admin import credentials, firestore
    FIREBASE_AVAILABLE = True
except ImportError:
    FIREBASE_AVAILABLE = False

# NetworkX for relationship graphs
try:
    import networkx as nx
    NETWORKX_AVAILABLE = True
except ImportError:
    NETWORKX_AVAILABLE = False

# Page configuration
st.set_page_config(
    page_title="Firebase Relationship Insights - StanseProject",
    page_icon="🔥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .stAlert {
        margin-top: 1rem;
    }
    .metric-card {
        background-color: #f0f2f6;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .relationship-badge {
        background-color: #4CAF50;
        color: white;
        padding: 0.2rem 0.5rem;
        border-radius: 0.3rem;
        font-size: 0.8rem;
    }
</style>
""", unsafe_allow_html=True)

# All available collections
ALL_COLLECTIONS = [
    "breaking_news_notifications",
    "company_esg_by_ticker",
    "company_executive_statements_by_ticker",
    "company_news_by_ticker",
    "company_rankings",
    "company_rankings_by_ticker",
    "duel-image-reviews",
    "duel_matches",
    "duel_platform_revenue",
    "duel_questions",
    "duel_sequences",
    "ember_global_cache",
    "enhanced_company_rankings",
    "entityStances",
    "fec_company_consolidated",
    "fec_company_index",
    "fec_company_name_variants",
    "fec_company_pac_transfers_summary",
    "fec_company_party_summary",
    "fec_raw_candidates",
    "fec_raw_committees",
    "fec_raw_contributions_pac_to_candidate_24",
    "fec_raw_linkages",
    "fec_raw_transfers",
    "news",
    "news_embeddings",
    "news_fetch_logs",
    "news_image_generation",
    "news_images",
    "news_original",
    "news_prism_lens",
    "news_stanseradar_china",
    "news_stanseradar_china_consolidated",
    "notification_logs",
    "payment_methods",
    "promotion_codes",
    "revenue",
    "socialConnections",
    "subscription_events",
    "union_ACTIVE_FRONTS",
    "userCamera",
    "userLocations",
    "userNotifications",
    "user_credits",
    "user_persona_embeddings",
    "user_subscriptions",
    "users"
]

# Define collection relationships
COLLECTION_RELATIONSHIPS = {
    'news_prism_lens': {
        'joins': [
            {'collection': 'news', 'key': 'newsId', 'target_key': '_doc_id', 'type': 'left'},
            {'collection': 'users', 'key': 'userId', 'target_key': '_doc_id', 'type': 'left'}
        ],
        'description': 'User feedback on news articles'
    },
    'news': {
        'joins': [
            {'collection': 'news_embeddings', 'key': '_doc_id', 'target_key': '_doc_id', 'type': 'left'},
            {'collection': 'news_prism_lens', 'key': '_doc_id', 'target_key': 'newsId', 'type': 'left'}
        ],
        'description': 'News articles with embeddings and user feedback'
    },
    'news_embeddings': {
        'joins': [
            {'collection': 'news', 'key': '_doc_id', 'target_key': '_doc_id', 'type': 'left'}
        ],
        'description': 'News article embeddings'
    },
    'users': {
        'joins': [
            {'collection': 'enhanced_company_rankings', 'key': 'coreStanceType', 'target_key': '_doc_id', 'type': 'left'},
            {'collection': 'news_prism_lens', 'key': '_doc_id', 'target_key': 'userId', 'type': 'left'}
        ],
        'description': 'User profiles with stance types'
    },
    'enhanced_company_rankings': {
        'joins': [
            {'collection': 'users', 'key': '_doc_id', 'target_key': 'coreStanceType', 'type': 'left'}
        ],
        'description': 'Company rankings by stance type'
    }
}

def initialize_firebase():
    """Initialize Firebase connection with error handling - prioritize file credentials"""
    if not FIREBASE_AVAILABLE:
        st.error("❌ Firebase Admin SDK not available. Install with: `pip install firebase-admin`")
        return False

    try:
        if firebase_admin._apps:
            return True

        cred_dict = None

        # Priority 1: Try to load from pre-configured file
        try:
            with open(FIREBASE_CREDENTIALS_PATH, 'r') as f:
                cred_dict = json.load(f)
                st.session_state['credentials_source'] = 'file'
        except FileNotFoundError:
            pass

        # Priority 2: Fall back to session state (uploaded credentials)
        if cred_dict is None and 'firebase_config' in st.session_state:
            cred_dict = st.session_state['firebase_config']
            st.session_state['credentials_source'] = 'upload'

        if cred_dict is None:
            return False

        required_fields = ['type', 'project_id', 'private_key', 'client_email']
        for field in required_fields:
            if field not in cred_dict:
                st.error(f"❌ Missing required field in credentials: {field}")
                return False

        cred = credentials.Certificate(cred_dict)
        firebase_admin.initialize_app(cred)
        return True

    except Exception as e:
        st.error(f"❌ Firebase initialization error: {str(e)}")
        st.code(traceback.format_exc())
        return False

def is_user_collection(collection_name):
    """Check if collection requires user-specific access"""
    return collection_name.startswith("user")

def safe_nunique(series):
    """Safely get unique count, handling unhashable types"""
    try:
        return series.nunique()
    except TypeError:
        try:
            return series.astype(str).nunique()
        except:
            return "N/A (complex type)"

def get_column_type_info(series):
    """Get detailed type information for a column"""
    try:
        sample = series.dropna().iloc[0] if len(series.dropna()) > 0 else None
        if sample is not None:
            if isinstance(sample, (dict, list)):
                return f"{type(sample).__name__} (nested)"
            elif isinstance(sample, (int, float, np.number)):
                return "numeric"
            elif isinstance(sample, str):
                return "string"
            elif isinstance(sample, (datetime, pd.Timestamp)):
                return "datetime"
            else:
                return str(type(sample).__name__)
        return "unknown"
    except:
        return str(series.dtype)

def fetch_collection_data(collection_name, user_id=None, limit=1000, skip_user_filter=False):
    """Fetch data from a Firestore collection with improved handling"""
    query_log = []
    
    try:
        db_client = firestore.client()
        collection_ref = db_client.collection(collection_name)
        
        # Special handling for 'users' collection
        if collection_name == "users" and user_id and not skip_user_filter:
            query_log.append(f"🔍 Fetching user document by ID: {user_id}")
            try:
                doc = collection_ref.document(user_id).get()
                if doc.exists:
                    doc_data = doc.to_dict()
                    doc_data['_doc_id'] = doc.id
                    query_log.append(f"✅ Found user document")
                    return [doc_data], query_log
                else:
                    query_log.append(f"❌ No document found with ID: {user_id}")
                    return [], query_log
            except Exception as e:
                query_log.append(f"❌ Error fetching document: {str(e)}")
                return [], query_log
        
        # For other user collections, try field-based queries
        elif is_user_collection(collection_name) and user_id and not skip_user_filter:
            user_field_names = ['userId', 'user_id', 'uid', 'userID', 'user']
            docs = []
            
            for field_name in user_field_names:
                try:
                    query_log.append(f"🔍 Trying query: {collection_name}.where('{field_name}', '==', '{user_id}')")
                    query = collection_ref.where(field_name, '==', user_id).limit(limit)
                    docs = list(query.stream())
                    if docs:
                        query_log.append(f"✅ Found {len(docs)} documents using field '{field_name}'")
                        break
                    else:
                        query_log.append(f"⚠️ No results with field '{field_name}'")
                except Exception as e:
                    query_log.append(f"⚠️ Query failed for field '{field_name}': {str(e)}")
                    continue
            
            if not docs:
                query_log.append(f"❌ No documents found for user {user_id} in {collection_name}")
        else:
            query_log.append(f"🔍 Fetching all documents from {collection_name} (limit: {limit})")
            docs = list(collection_ref.limit(limit).stream())
            query_log.append(f"✅ Found {len(docs)} documents")
        
        # Convert to list of dictionaries
        data = []
        for doc in docs:
            try:
                doc_data = doc.to_dict()
                if doc_data:
                    doc_data['_doc_id'] = doc.id
                    data.append(doc_data)
            except Exception as e:
                query_log.append(f"⚠️ Error processing document {doc.id}: {str(e)}")
                continue
        
        return data, query_log
        
    except Exception as e:
        query_log.append(f"❌ Error fetching {collection_name}: {str(e)}")
        return [], query_log

def detect_relationships(selected_collections):
    """Detect possible relationships between selected collections"""
    relationships = []
    
    for coll in selected_collections:
        if coll in COLLECTION_RELATIONSHIPS:
            for join_info in COLLECTION_RELATIONSHIPS[coll]['joins']:
                target_coll = join_info['collection']
                if target_coll in selected_collections:
                    relationships.append({
                        'source': coll,
                        'target': target_coll,
                        'key': join_info['key'],
                        'target_key': join_info['target_key'],
                        'type': join_info['type']
                    })
    
    return relationships

def perform_join(df1, df2, key1, key2, how='left', suffix1='_left', suffix2='_right'):
    """Perform a join between two dataframes"""
    try:
        # Ensure keys exist
        if key1 not in df1.columns or key2 not in df2.columns:
            return None, f"Key mismatch: {key1} not in first df or {key2} not in second df"
        
        # Perform merge
        merged = df1.merge(df2, left_on=key1, right_on=key2, how=how, suffixes=(suffix1, suffix2))
        return merged, None
    except Exception as e:
        return None, str(e)

def analyze_stance_feedback(news_prism_df, users_df):
    """Analyze user feedback by stance type"""
    insights = []
    
    try:
        # Join news_prism_lens with users on userId
        if 'userId' in news_prism_df.columns and '_doc_id' in users_df.columns:
            merged = news_prism_df.merge(
                users_df[['_doc_id', 'coreStanceType']], 
                left_on='userId', 
                right_on='_doc_id', 
                how='left'
            )
            
            if 'coreStanceType' in merged.columns:
                insights.append("### 🎯 User Feedback by Stance Type")
                
                # Count feedback by stance type
                stance_counts = merged['coreStanceType'].value_counts()
                insights.append(f"\n**Total Stances Represented**: {len(stance_counts)}")
                
                for stance, count in stance_counts.items():
                    if pd.notna(stance):
                        insights.append(f"- **{stance}**: {count:,} feedback entries")
                
                # Analyze support/oppose patterns
                if 'userSupport' in merged.columns:
                    support_by_stance = merged.groupby('coreStanceType')['userSupport'].agg(['sum', 'count', 'mean'])
                    insights.append(f"\n**Support Patterns by Stance:**")
                    for stance in support_by_stance.index:
                        if pd.notna(stance):
                            total = support_by_stance.loc[stance, 'count']
                            support = support_by_stance.loc[stance, 'sum']
                            pct = (support / total * 100) if total > 0 else 0
                            insights.append(f"- **{stance}**: {support:.0f}/{total:.0f} support ({pct:.1f}%)")
                
                return insights, merged
    except Exception as e:
        insights.append(f"⚠️ Error analyzing stance feedback: {str(e)}")
    
    return insights, None

def analyze_company_rankings_by_stance(rankings_df, users_df):
    """Analyze company rankings by stance type"""
    insights = []
    
    try:
        insights.append("### 🏢 Company Rankings by Stance Type")
        
        # The stanceType is the document ID in enhanced_company_rankings
        if '_doc_id' in rankings_df.columns:
            stance_types = rankings_df['_doc_id'].unique()
            insights.append(f"\n**Stance Types in Rankings**: {len(stance_types)}")
            
            for stance in stance_types[:8]:  # Show first 8
                if pd.notna(stance):
                    stance_data = rankings_df[rankings_df['_doc_id'] == stance]
                    
                    # Analyze support/oppose companies
                    support_companies = []
                    oppose_companies = []
                    
                    for _, row in stance_data.iterrows():
                        if 'supportCompanies' in row and isinstance(row['supportCompanies'], list):
                            support_companies.extend(row['supportCompanies'])
                        if 'opposeCompanies' in row and isinstance(row['opposeCompanies'], list):
                            oppose_companies.extend(row['opposeCompanies'])
                    
                    insights.append(f"\n**{stance}**:")
                    insights.append(f"  - Support Companies: {len(support_companies)}")
                    insights.append(f"  - Oppose Companies: {len(oppose_companies)}")
                    
                    if support_companies:
                        top_support = pd.Series(support_companies).value_counts().head(3)
                        insights.append(f"  - Top Support: {', '.join([f'{k}({v})' for k, v in top_support.items()])}")
                    
                    if oppose_companies:
                        top_oppose = pd.Series(oppose_companies).value_counts().head(3)
                        insights.append(f"  - Top Oppose: {', '.join([f'{k}({v})' for k, v in top_oppose.items()])}")
        
        # Cross-reference with users
        if 'coreStanceType' in users_df.columns:
            user_stances = users_df['coreStanceType'].value_counts()
            insights.append(f"\n**User Distribution by Stance:**")
            for stance, count in user_stances.head(8).items():
                if pd.notna(stance):
                    insights.append(f"- **{stance}**: {count:,} users")
    
    except Exception as e:
        insights.append(f"⚠️ Error analyzing company rankings: {str(e)}")
    
    return insights

def create_relationship_visualizations(dataframes, relationships):
    """Create visualizations showing relationships between collections"""
    
    st.subheader("🔗 Collection Relationships")
    
    # Create network graph if networkx is available
    if NETWORKX_AVAILABLE and len(relationships) > 0:
        G = nx.DiGraph()
        
        for rel in relationships:
            G.add_edge(rel['source'], rel['target'], 
                      key=f"{rel['key']}→{rel['target_key']}")
        
        # Create positions
        pos = nx.spring_layout(G, k=2, iterations=50)
        
        # Create edge trace
        edge_x = []
        edge_y = []
        for edge in G.edges():
            x0, y0 = pos[edge[0]]
            x1, y1 = pos[edge[1]]
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])
        
        edge_trace = go.Scatter(
            x=edge_x, y=edge_y,
            line=dict(width=2, color='#888'),
            hoverinfo='none',
            mode='lines')
        
        # Create node trace
        node_x = []
        node_y = []
        node_text = []
        node_size = []
        
        for node in G.nodes():
            x, y = pos[node]
            node_x.append(x)
            node_y.append(y)
            node_text.append(f"{node}<br>{len(dataframes.get(node, pd.DataFrame()))} records")
            node_size.append(30 + len(dataframes.get(node, pd.DataFrame())) / 10)
        
        node_trace = go.Scatter(
            x=node_x, y=node_y,
            mode='markers+text',
            hoverinfo='text',
            text=[n.replace('_', ' ').title() for n in G.nodes()],
            textposition="top center",
            hovertext=node_text,
            marker=dict(
                showscale=True,
                colorscale='YlGnBu',
                size=node_size,
                color=[len(dataframes.get(n, pd.DataFrame())) for n in G.nodes()],
                colorbar=dict(
                    thickness=15,
                    title='Records',
                    xanchor='left',
                    titleside='right'
                ),
                line_width=2))
        
        fig = go.Figure(data=[edge_trace, node_trace],
                       layout=go.Layout(
                           title='Collection Relationship Network',
                           showlegend=False,
                           hovermode='closest',
                           margin=dict(b=0,l=0,r=0,t=40),
                           xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
                           yaxis=dict(showgrid=False, zeroline=False, showticklabels=False))
                       )
        
        st.plotly_chart(fig, use_container_width=True)
    
    # Show relationship table
    if relationships:
        st.markdown("**Detected Relationships:**")
        rel_df = pd.DataFrame(relationships)
        st.dataframe(rel_df, use_container_width=True)

def create_stance_visualizations(merged_data, collection_name):
    """Create stance-specific visualizations"""
    
    if 'coreStanceType' not in merged_data.columns:
        return
    
    st.subheader("🎯 Stance Analysis")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Stance distribution
        stance_counts = merged_data['coreStanceType'].value_counts()
        fig = px.pie(
            values=stance_counts.values,
            names=stance_counts.index,
            title="Distribution by Stance Type"
        )
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # Support/Oppose by stance
        if 'userSupport' in merged_data.columns:
            support_by_stance = merged_data.groupby('coreStanceType')['userSupport'].agg(['sum', 'count'])
            support_by_stance['oppose'] = support_by_stance['count'] - support_by_stance['sum']
            
            fig = go.Figure(data=[
                go.Bar(name='Support', x=support_by_stance.index, y=support_by_stance['sum']),
                go.Bar(name='Oppose', x=support_by_stance.index, y=support_by_stance['oppose'])
            ])
            fig.update_layout(barmode='stack', title='Support vs Oppose by Stance Type')
            st.plotly_chart(fig, use_container_width=True)

def analyze_dataframe(df, collection_name):
    """Generate insights from a dataframe"""
    insights = []
    
    if df.empty:
        return ["⚠️ No data available for analysis"]
    
    try:
        insights.append(f"### 📊 Overview")
        insights.append(f"- **Total Records**: {len(df):,}")
        insights.append(f"- **Total Columns**: {len(df.columns)}")
        insights.append(f"- **Memory Usage**: {df.memory_usage(deep=True).sum() / 1024:.2f} KB")
        
        # Collection-specific insights
        if collection_name == 'news_prism_lens':
            insights.append(f"\n### 📰 News Feedback Insights")
            if 'userSupport' in df.columns:
                support_count = df['userSupport'].sum()
                total = len(df)
                insights.append(f"- **Support**: {support_count:.0f} ({support_count/total*100:.1f}%)")
                insights.append(f"- **Oppose**: {total-support_count:.0f} ({(total-support_count)/total*100:.1f}%)")
            
            if 'newsId' in df.columns:
                unique_news = df['newsId'].nunique()
                insights.append(f"- **Unique News Articles**: {unique_news:,}")
            
            if 'userId' in df.columns:
                unique_users = df['userId'].nunique()
                insights.append(f"- **Unique Users**: {unique_users:,}")
        
        elif collection_name == 'users':
            insights.append(f"\n### 👥 User Insights")
            if 'coreStanceType' in df.columns:
                stance_types = df['coreStanceType'].nunique()
                insights.append(f"- **Unique Stance Types**: {stance_types}")
                top_stances = df['coreStanceType'].value_counts().head(5)
                insights.append(f"- **Top Stances**:")
                for stance, count in top_stances.items():
                    if pd.notna(stance):
                        insights.append(f"  - {stance}: {count}")
        
        elif collection_name == 'enhanced_company_rankings':
            insights.append(f"\n### 🏢 Company Rankings Insights")
            if '_doc_id' in df.columns:
                stance_types = df['_doc_id'].nunique()
                insights.append(f"- **Stance Types Covered**: {stance_types}")
            
            # Analyze support/oppose companies
            total_support = 0
            total_oppose = 0
            for _, row in df.iterrows():
                if 'supportCompanies' in row and isinstance(row['supportCompanies'], list):
                    total_support += len(row['supportCompanies'])
                if 'opposeCompanies' in row and isinstance(row['opposeCompanies'], list):
                    total_oppose += len(row['opposeCompanies'])
            
            insights.append(f"- **Total Support Companies**: {total_support:,}")
            insights.append(f"- **Total Oppose Companies**: {total_oppose:,}")
        
        # Show column names
        insights.append(f"\n### 📋 Columns")
        col_list = []
        for col in df.columns:
            col_type = get_column_type_info(df[col])
            if "nested" in col_type:
                col_list.append(f"{col} ({col_type})")
            else:
                col_list.append(col)
        insights.append(f"```\n{', '.join(col_list)}\n```")
        
        # Numeric columns
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        if numeric_cols:
            insights.append(f"\n### 🔢 Numeric Columns ({len(numeric_cols)})")
            for col in numeric_cols[:5]:
                non_null = df[col].notna().sum()
                if non_null > 0:
                    insights.append(
                        f"- **{col}**: Mean={df[col].mean():.2f}, "
                        f"Median={df[col].median():.2f}, "
                        f"Min={df[col].min():.2f}, "
                        f"Max={df[col].max():.2f}"
                    )
        
        # Categorical columns
        categorical_cols = df.select_dtypes(include=['object', 'string']).columns.tolist()
        if categorical_cols:
            insights.append(f"\n### 📝 Text/Categorical Columns ({len(categorical_cols)})")
            for col in categorical_cols[:5]:
                col_type = get_column_type_info(df[col])
                unique_count = safe_nunique(df[col])
                
                if "nested" in col_type:
                    insights.append(f"- **{col}**: Complex nested data ({col_type})")
                else:
                    insights.append(f"- **{col}**: {unique_count:,} unique values")
                    if isinstance(unique_count, int) and 0 < unique_count <= 10:
                        try:
                            top_values = df[col].value_counts().head(3)
                            top_str = ', '.join([f"{k} ({v})" for k, v in top_values.items()])
                            insights.append(f"  - Top: {top_str}")
                        except:
                            pass
        
        # Missing data
        missing = df.isnull().sum()
        if missing.sum() > 0:
            insights.append(f"\n### ⚠️ Missing Data")
            insights.append(f"- **Total missing values**: {missing.sum():,}")
            top_missing = missing[missing > 0].sort_values(ascending=False).head(5)
            for col, count in top_missing.items():
                pct = (count / len(df)) * 100
                insights.append(f"  - **{col}**: {count:,} ({pct:.1f}%)")
        else:
            insights.append(f"\n### ✅ Data Quality")
            insights.append(f"- No missing values detected!")
    
    except Exception as e:
        insights.append(f"\n⚠️ Error during analysis: {str(e)}")
    
    return insights

def create_visualizations(df, collection_name):
    """Create visualizations based on dataframe content"""
    if df.empty:
        st.warning("⚠️ No data to visualize")
        return
    
    try:
        numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
        categorical_cols = []
        
        for col in df.select_dtypes(include=['object', 'string']).columns:
            col_type = get_column_type_info(df[col])
            if "nested" not in col_type:
                categorical_cols.append(col)
        
        numeric_cols = [col for col in numeric_cols if not col.startswith('_')]
        categorical_cols = [col for col in categorical_cols if not col.startswith('_')]
        
        col1, col2 = st.columns(2)
        
        with col1:
            if numeric_cols:
                st.subheader("📊 Numeric Distribution")
                selected_numeric = st.selectbox(
                    "Select numeric column",
                    numeric_cols,
                    key=f"numeric_{collection_name}"
                )
                if selected_numeric:
                    fig = px.histogram(
                        df, 
                        x=selected_numeric, 
                        title=f"Distribution of {selected_numeric}",
                        nbins=30
                    )
                    fig.update_layout(showlegend=False)
                    st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("No numeric columns available")
        
        with col2:
            if categorical_cols:
                st.subheader("📈 Categorical Distribution")
                selected_categorical = st.selectbox(
                    "Select categorical column",
                    categorical_cols,
                    key=f"categorical_{collection_name}"
                )
                if selected_categorical:
                    try:
                        value_counts = df[selected_categorical].value_counts().head(15)
                        fig = px.bar(
                            x=value_counts.index,
                            y=value_counts.values,
                            title=f"Top 15 {selected_categorical}",
                            labels={'x': selected_categorical, 'y': 'Count'}
                        )
                        fig.update_layout(showlegend=False)
                        st.plotly_chart(fig, use_container_width=True)
                    except Exception as e:
                        st.warning(f"Could not visualize: {str(e)}")
            else:
                st.info("No categorical columns available")
    
    except Exception as e:
        st.error(f"Error creating visualizations: {str(e)}")

# Initialize session state
if 'firebase_initialized' not in st.session_state:
    st.session_state['firebase_initialized'] = False

# Main App Header
st.title("🔥 Firebase Relationship Insights - StanseProject")
st.markdown("**Project ID**: `stanseproject` | **Advanced Analytics with Intelligent Joins**")
st.divider()

# Sidebar Configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    
    st.subheader("1️⃣ Firebase Credentials")

    if not FIREBASE_AVAILABLE:
        st.error("❌ Firebase Admin SDK not installed")
        st.code("pip install firebase-admin")
    else:
        # Check if pre-configured credentials file exists
        file_credentials_exist = False
        try:
            with open(FIREBASE_CREDENTIALS_PATH, 'r') as f:
                json.load(f)
            file_credentials_exist = True
        except (FileNotFoundError, json.JSONDecodeError):
            pass

        if file_credentials_exist:
            st.success("✅ Pre-configured credentials found")
            st.info(f"📁 Using: `{FIREBASE_CREDENTIALS_PATH}`")
        else:
            # Fallback: allow manual upload if file not found
            credentials_method = st.radio(
                "Input method:",
                ["📁 Upload JSON", "📋 Paste JSON"],
                label_visibility="collapsed"
            )

            if credentials_method == "📁 Upload JSON":
                uploaded_file = st.file_uploader(
                    "Upload service account JSON",
                    type=['json']
                )
                if uploaded_file:
                    try:
                        cred_dict = json.load(uploaded_file)
                        st.session_state['firebase_config'] = cred_dict
                        st.success("✅ Credentials loaded")
                    except Exception as e:
                        st.error(f"❌ Error: {str(e)}")
            else:
                cred_text = st.text_area(
                    "Paste service account JSON",
                    height=150,
                    placeholder='{"type": "service_account", ...}'
                )
                if st.button("Load Credentials", type="secondary"):
                    try:
                        cred_dict = json.loads(cred_text)
                        st.session_state['firebase_config'] = cred_dict
                        st.success("✅ Credentials loaded")
                        st.rerun()
                    except Exception as e:
                        st.error(f"❌ Invalid JSON: {str(e)}")
    
    st.divider()
    
    st.subheader("2️⃣ User Authentication")
    user_id = st.text_input(
        "Your User ID",
        placeholder="Enter your user ID"
    )
    
    if user_id:
        st.session_state['user_id'] = user_id
        st.success(f"✅ User: `{user_id[:15]}...`")
    
    explore_mode = st.checkbox(
        "🔓 Explore Mode",
        value=False,
        help="Disable user filtering"
    )
    
    if explore_mode:
        st.warning("⚠️ User filters disabled")
    
    st.divider()
    
    st.subheader("3️⃣ Select Collections")
    
    # Suggest related collections
    st.info("💡 **Suggested for Relationship Analysis:**\n- news_prism_lens + news + users\n- users + enhanced_company_rankings")
    
    collection_filter = st.selectbox(
        "Filter by category:",
        ["All Collections", "Relationship Analysis", "Company Data", "News Data", "User Data"]
    )
    
    if collection_filter == "Relationship Analysis":
        filtered_collections = ["news_prism_lens", "news", "news_embeddings", "users", "enhanced_company_rankings"]
    elif collection_filter == "Company Data":
        filtered_collections = [c for c in ALL_COLLECTIONS if 'company' in c.lower()]
    elif collection_filter == "News Data":
        filtered_collections = [c for c in ALL_COLLECTIONS if 'news' in c.lower()]
    elif collection_filter == "User Data":
        filtered_collections = [c for c in ALL_COLLECTIONS if c.startswith('user')]
    else:
        filtered_collections = ALL_COLLECTIONS
    
    selected_collections = st.multiselect(
        f"Choose from {len(filtered_collections)} collections:",
        filtered_collections,
        default=["news_prism_lens", "users"] if collection_filter == "Relationship Analysis" else []
    )
    
    query_limit = st.slider(
        "Max records per collection",
        min_value=100,
        max_value=5000,
        value=1000,
        step=100
    )
    
    show_query_log = st.checkbox("🐛 Show Query Log", value=False)
    enable_joins = st.checkbox("🔗 Enable Automatic Joins", value=True, help="Automatically join related collections")
    
    st.divider()
    
    fetch_button = st.button(
        "🔍 Fetch & Analyze Data",
        type="primary",
        use_container_width=True
    )

# Check if credentials are available (either from file or session)
def credentials_available():
    # Check file first
    try:
        with open(FIREBASE_CREDENTIALS_PATH, 'r') as f:
            json.load(f)
        return True
    except (FileNotFoundError, json.JSONDecodeError):
        pass
    # Check session state
    return 'firebase_config' in st.session_state

# Main Content
if not credentials_available():
    st.info("👈 **Get Started**: Upload Firebase credentials in the sidebar")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        ### 🚀 Quick Start
        
        1. Upload Firebase credentials
        2. Enter your User ID (optional)
        3. Select collections to analyze
        4. Enable "Automatic Joins" for relationship insights
        5. Click "Fetch & Analyze Data"
        """)
    
    with col2:
        st.markdown("""
        ### ✨ Advanced Features
        
        - 🔗 **Intelligent Joins**: Automatically connects related collections
        - 🎯 **Stance Analysis**: Analyze by 8 coreStanceTypes
        - 🏢 **Company Rankings**: Support/Oppose patterns
        - 📰 **News Feedback**: User engagement insights
        - 📊 **Network Graphs**: Visualize relationships
        """)
    
    st.divider()
    st.subheader("🔗 Collection Relationships")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        **News Chain**
        - news_prism_lens → news
        - news → news_embeddings
        - Links via newsId/titleHash
        """)
    
    with col2:
        st.markdown("""
        **User Stance**
        - users → enhanced_company_rankings
        - Links via coreStanceType
        - 8 stance types
        """)
    
    with col3:
        st.markdown("""
        **Feedback Loop**
        - news_prism_lens → users
        - Support/Oppose tracking
        - User engagement metrics
        """)

else:
    if not st.session_state.get('firebase_initialized', False):
        with st.spinner("🔄 Initializing Firebase..."):
            if initialize_firebase():
                st.session_state['firebase_initialized'] = True
                st.success("✅ Firebase connected!")
            else:
                st.error("❌ Failed to initialize Firebase")
                st.stop()
    
    if fetch_button:
        if not selected_collections:
            st.warning("⚠️ Please select at least one collection")
        else:
            st.header("📊 Data Analysis Results")
            
            # Detect relationships
            relationships = detect_relationships(selected_collections) if enable_joins else []
            
            if relationships:
                st.success(f"🔗 Detected {len(relationships)} relationship(s) between selected collections!")
            
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            all_dataframes = {}
            
            # Fetch all collections
            for idx, collection in enumerate(selected_collections):
                progress = (idx + 1) / len(selected_collections)
                progress_bar.progress(progress)
                status_text.text(f"Processing {collection}... ({idx + 1}/{len(selected_collections)})")
                
                with st.expander(f"📁 {collection}", expanded=True):
                    if is_user_collection(collection) and not explore_mode:
                        if not user_id:
                            st.warning(f"⚠️ Requires user authentication")
                            continue
                        st.info(f"🔒 User-specific: `{user_id[:15]}...`")
                    elif is_user_collection(collection) and explore_mode:
                        st.warning(f"🔓 Explore Mode: All data")
                    else:
                        st.info("🌐 Public collection")
                    
                    with st.spinner(f"Fetching {collection}..."):
                        data, query_log = fetch_collection_data(
                            collection, 
                            user_id if not explore_mode else None, 
                            query_limit,
                            skip_user_filter=explore_mode
                        )
                    
                    if show_query_log and query_log:
                        st.markdown("**🐛 Query Log:**")
                        st.code("\n".join(query_log), language="text")
                    
                    if not data:
                        st.warning(f"📭 No data found")
                        continue
                    
                    df = pd.DataFrame(data)
                    all_dataframes[collection] = df
                    
                    # Metrics
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("📊 Records", f"{len(df):,}")
                    with col2:
                        st.metric("📋 Columns", len(df.columns))
                    with col3:
                        st.metric("💾 Memory", f"{df.memory_usage(deep=True).sum() / 1024:.1f} KB")
                    with col4:
                        st.metric("🔢 Numeric", len(df.select_dtypes(include=[np.number]).columns))
                    
                    # Tabs
                    tab1, tab2, tab3, tab4 = st.tabs(["📋 Preview", "📊 Insights", "📈 Visualizations", "🔍 Raw"])
                    
                    with tab1:
                        st.dataframe(df.head(100), use_container_width=True, height=400)
                    
                    with tab2:
                        insights = analyze_dataframe(df, collection)
                        for insight in insights:
                            st.markdown(insight)
                    
                    with tab3:
                        create_visualizations(df, collection)
                    
                    with tab4:
                        st.json(data[0] if data else {}, expanded=True)
                        
                        try:
                            csv = df.to_csv(index=False)
                            st.download_button(
                                "📥 Download CSV",
                                csv,
                                f"{collection}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                                "text/csv",
                                key=f"download_{collection}"
                            )
                        except:
                            st.warning("CSV export may have issues with nested data")
            
            progress_bar.empty()
            status_text.empty()
            
            # Relationship Analysis
            if enable_joins and len(all_dataframes) > 1:
                st.divider()
                st.header("🔗 Relationship Analysis")
                
                # Show relationship network
                create_relationship_visualizations(all_dataframes, relationships)
                
                # Perform specific analyses
                if 'news_prism_lens' in all_dataframes and 'users' in all_dataframes:
                    st.divider()
                    st.header("🎯 Stance-Based Feedback Analysis")
                    
                    insights, merged_df = analyze_stance_feedback(
                        all_dataframes['news_prism_lens'],
                        all_dataframes['users']
                    )
                    
                    for insight in insights:
                        st.markdown(insight)
                    
                    if merged_df is not None:
                        create_stance_visualizations(merged_df, 'news_prism_lens')
                
                if 'enhanced_company_rankings' in all_dataframes and 'users' in all_dataframes:
                    st.divider()
                    st.header("🏢 Company Rankings by Stance")
                    
                    insights = analyze_company_rankings_by_stance(
                        all_dataframes['enhanced_company_rankings'],
                        all_dataframes['users']
                    )
                    
                    for insight in insights:
                        st.markdown(insight)
                
                # Cross-collection comparison
                st.divider()
                st.header("📊 Cross-Collection Summary")
                
                comparison_data = {
                    'Collection': list(all_dataframes.keys()),
                    'Records': [len(df) for df in all_dataframes.values()],
                    'Columns': [len(df.columns) for df in all_dataframes.values()],
                    'Memory (KB)': [df.memory_usage(deep=True).sum() / 1024 for df in all_dataframes.values()]
                }
                comparison_df = pd.DataFrame(comparison_data)
                
                col1, col2 = st.columns(2)
                
                with col1:
                    fig = px.bar(
                        comparison_df,
                        x='Collection',
                        y='Records',
                        title="Records per Collection",
                        color='Records',
                        color_continuous_scale='viridis'
                    )
                    fig.update_layout(xaxis_tickangle=-45)
                    st.plotly_chart(fig, use_container_width=True)
                
                with col2:
                    fig = px.bar(
                        comparison_df,
                        x='Collection',
                        y='Columns',
                        title="Columns per Collection",
                        color='Columns',
                        color_continuous_scale='plasma'
                    )
                    fig.update_layout(xaxis_tickangle=-45)
                    st.plotly_chart(fig, use_container_width=True)
                
                st.dataframe(comparison_df, use_container_width=True)
            
            st.success(f"✅ Analysis complete! Processed {len(all_dataframes)} collection(s)")
    
    else:
        st.info("👈 Select collections and click **'Fetch & Analyze Data'**")
        
        st.markdown("""
        ### 🎯 Ready for Advanced Analysis
        
        **Recommended Collection Combinations:**
        
        1. **User Feedback Analysis**
           - Select: `news_prism_lens` + `users`
           - Insights: User support/oppose patterns by stance type
        
        2. **Company Stance Analysis**
           - Select: `users` + `enhanced_company_rankings`
           - Insights: Company support/oppose by user stance types
        
        3. **Complete News Chain**
           - Select: `news_prism_lens` + `news` + `news_embeddings`
           - Insights: Full news article lifecycle with user feedback
        
        4. **Full Relationship Map**
           - Select all 5: `news_prism_lens`, `news`, `news_embeddings`, `users`, `enhanced_company_rankings`
           - Insights: Complete relationship network with all connections
        
        ### 💡 Features
        
        - ✅ Automatic relationship detection
        - ✅ Intelligent joins between collections
        - ✅ Stance-based analysis (8 types)
        - ✅ Company support/oppose tracking
        - ✅ User feedback patterns
        - ✅ Network visualization
        - ✅ Cross-collection insights
        """)
